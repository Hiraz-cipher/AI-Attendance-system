"""Compare Haar and YOLOv8 on saved images without changing original evidence."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time
from datetime import datetime, timezone

BACKENDS = ('opencv', 'yolov8n')
CONDITIONS = {'lighting': ('bright', 'normal'),
              'pose': ('frontal', 'left', 'right', 'up', 'down')}
EXTENSIONS = {'.jpg', '.jpeg', '.png'}


def collect_images(project):
    base = Path(project) / 'Models' / 'eval_data'
    items = []
    for kind, conditions in CONDITIONS.items():
        for condition in conditions:
            folder = base / kind / condition
            for path in sorted(folder.glob('*/*')):
                if path.is_file() and path.suffix.lower() in EXTENSIONS:
                    items.append({'test_type': kind, 'condition': condition,
                                  'participant': path.parent.name,
                                  'image': path.relative_to(project).as_posix(),
                                  'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    return items


def write_csv(path, rows, fields):
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def detect(api, backend, path):
    start = time.perf_counter()
    try:
        faces = api.extract_faces(img_path=str(path), detector_backend=backend,
                                  enforce_detection=True, align=False)
        count = len(faces)
        status = 'one_face' if count == 1 else 'miss' if count == 0 else 'multiple_faces'
        error = ''
    except ValueError as exc:
        # Only DeepFace's explicit no-detection exception represents a miss.
        # Invalid inputs/dependency errors must stay errors.
        if 'face could not be detected' in str(exc).lower():
            count, status, error = 0, 'miss', ''
        else:
            count, status, error = None, 'error', f'{type(exc).__name__}: {exc}'
    except Exception as exc:
        count, status, error = None, 'error', f'{type(exc).__name__}: {exc}'
    return {'faces_found': count, 'status': status, 'error': error,
            'latency_ms': round((time.perf_counter() - start) * 1000, 4)}


def percentile(values, fraction):
    values = sorted(values)
    if not values:
        return ''
    position = (len(values) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(values) - 1)
    return round(values[low] + (values[high] - values[low]) * (position - low), 4)


def summarise(rows):
    output = []
    keys = sorted({(r['backend'], r['test_type'], r['condition']) for r in rows})
    for backend, kind, condition in keys:
        group = [r for r in rows if (r['backend'], r['test_type'], r['condition']) == (backend, kind, condition)]
        times = [r['latency_ms'] for r in group if r['status'] != 'error']
        counts = {s: sum(r['status'] == s for r in group)
                  for s in ('one_face', 'miss', 'multiple_faces', 'error')}
        output.append({'backend': backend, 'test_type': kind, 'condition': condition,
                       'n_images': len(group), **counts,
                       'one_face_rate_pct': round(100 * counts['one_face'] / len(group), 2),
                       'mean_latency_ms': round(statistics.mean(times), 4) if times else '',
                       'median_latency_ms': percentile(times, .5),
                       'p95_latency_ms': percentile(times, .95),
                       'n_timed_nonerror_images': len(times)})
    return output


def environment():
    packages = {}
    for name in ('deepface', 'ultralytics', 'opencv-python', 'tensorflow', 'torch', 'numpy'):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = 'not installed under this package name'
    return {'python': sys.version, 'executable': sys.executable,
            'system': platform.platform(), 'processor': platform.processor(),
            'cpu_count': os.cpu_count(), 'packages': packages}


def run(project, *, api=None, output_root=None, inventory_only=False):
    project = Path(project).resolve()
    items = collect_images(project)
    if not items:
        print('No saved bright, normal-light or pose images found under Models/eval_data.')
        return 2, None
    root = Path(output_root) if output_root else project / 'evidence' / 'detector_saved_images'
    # Prevent accidental overwrite of original data/results, including via symlinks.
    root = root.resolve()
    for protected in (project / 'Models' / 'results', project / 'Models' / 'eval_data'):
        if root == protected.resolve() or protected.resolve() in root.parents:
            raise ValueError('Output must be outside Models/results and Models/eval_data.')
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = root / run_id
    output.mkdir(parents=True, exist_ok=False)
    fields = ['test_type', 'condition', 'participant', 'image', 'sha256']
    write_csv(output / 'input_manifest.csv', items, fields)
    info = {'run_id': run_id, 'created_utc': datetime.now(timezone.utc).isoformat(),
            'environment': environment(), 'input_kind': 'previously captured face crops',
            'low_light': 'not evaluated', 'image_count': len(items),
            'metric': 'Exactly one returned face per saved image; errors remain in denominator.',
            'timing': 'extract_faces call including image read/extraction, excluding model initialization and warm-up; not camera FPS or attendance latency',
            'backend_order': list(BACKENDS), 'backend_status': {}, 'status': 'inventory_only'}
    rows = []
    if not inventory_only:
        if api is None:
            try:
                from deepface import DeepFace
                api = DeepFace
            except Exception as exc:
                info['status'] = 'dependency_error'
                info['error'] = f'{type(exc).__name__}: {exc}'
        if api is not None:
            for backend in BACKENDS:
                print(f'Loading {backend}...', flush=True)
                start = time.perf_counter()
                try:
                    api.build_model(model_name=backend, task='face_detector')
                    load_ms = (time.perf_counter() - start) * 1000
                    warmup = detect(api, backend, project / items[0]['image'])
                    if warmup['status'] == 'error':
                        raise RuntimeError(warmup['error'])
                except Exception as exc:
                    info['backend_status'][backend] = {'status': 'unavailable',
                        'error': f'{type(exc).__name__}: {exc}',
                        'setup_elapsed_ms': round((time.perf_counter() - start) * 1000, 4)}
                    print(f'{backend} could not run. See run.json for the error.', flush=True)
                    continue
                errors = 0
                for index, item in enumerate(items, 1):
                    result = detect(api, backend, project / item['image'])
                    rows.append({'backend': backend, **item, **result})
                    errors += result['status'] == 'error'
                    if index % 25 == 0 or index == len(items):
                        print(f'{backend}: {index}/{len(items)} images', flush=True)
                info['backend_status'][backend] = {'status': 'completed' if errors == 0 else 'completed_with_errors',
                    'model_initialization_ms': round(load_ms, 4), 'warmup_ms': warmup['latency_ms'],
                    'n_attempted': len(items), 'errors': errors}
            complete = all(info['backend_status'].get(b, {}).get('status') == 'completed' for b in BACKENDS)
            info['status'] = 'completed' if complete else 'incomplete'
    write_csv(output / 'detector_comparison.csv', rows,
              ['backend', *fields, 'faces_found', 'status', 'error', 'latency_ms'])
    summary = summarise(rows)
    write_csv(output / 'detector_summary.csv', summary,
              ['backend', 'test_type', 'condition', 'n_images', 'one_face', 'miss',
               'multiple_faces', 'error', 'one_face_rate_pct', 'mean_latency_ms',
               'median_latency_ms', 'p95_latency_ms', 'n_timed_nonerror_images'])
    # Detect unexpected concurrent edits rather than treating different inputs as paired.
    changed = [item['image'] for item in items
               if not (project / item['image']).is_file()
               or hashlib.sha256((project / item['image']).read_bytes()).hexdigest() != item['sha256']]
    info['changed_inputs'] = changed
    if changed:
        info['status'] = 'inputs_changed'
    (output / 'run.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    lines = ['Haar and YOLOv8 saved-image comparison', f"Run status: {info['status']}",
             f'Input images: {len(items)}', 'Low-light performance: not evaluated', '',
             'Haar Cascade and YOLOv8 use the previously captured face images.',
             'No new camera captures are required for this run.', '',
             'Columns: backend | group | condition | exactly-one-face / attempted | errors | mean ms']
    for row in summary:
        lines.append(f"{row['backend']} | {row['test_type']} | {row['condition']} | "
                     f"{row['one_face']}/{row['n_images']} ({row['one_face_rate_pct']}%) | "
                     f"{row['error']} | {row['mean_latency_ms']}")
    if info['status'] != 'completed':
        lines += ['', 'This run is not a completed two-detector comparison. Check run.json.']
    (output / 'SUMMARY.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f"\nRun status: {info['status']}\nResults: {output}")
    success = info['status'] in ('completed', 'inventory_only')
    return (0 if success else 1), output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory-only', action='store_true', help='Check saved inputs without loading models.')
    args = parser.parse_args()
    code, _ = run(Path(__file__).resolve().parents[1], inventory_only=args.inventory_only)
    return code


if __name__ == '__main__':
    os.environ.setdefault('TF_USE_LEGACY_KERAS', '1')
    raise SystemExit(main())
