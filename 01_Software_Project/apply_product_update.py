"""Back up and install product UI/profiles without replacing private station data."""
import argparse,ast,hashlib,json,shutil
from pathlib import Path
from datetime import datetime
SOURCE=Path(__file__).resolve().parent

def patch_app(text):
 tree=ast.parse(text);lines=text.splitlines(keepends=True);remove=set()
 for node in tree.body:
  if isinstance(node,ast.ImportFrom) and node.module=='liveness_pilot':remove.update(range(node.lineno-1,node.end_lineno))
  if isinstance(node,ast.FunctionDef) and node.name in ('liveness_pilot_page','liveness_pilot_feed','generate_liveness_pilot_frames'):
   first=min([node.lineno]+[decorator.lineno for decorator in node.decorator_list]);remove.update(range(first-1,node.end_lineno))
 text=''.join(line for index,line in enumerate(lines) if index not in remove)
 hook=''
 if 'register_dashboard(app,' not in text:hook+='from dashboard_analytics import register_dashboard\nregister_dashboard(app, db_path=DB_FILE, dataset_dir=DATASET_DIR)\n'
 if 'register_students(app,' not in text:hook+='from students import register_students\nregister_students(app, db_path=DB_FILE, dataset_dir=DATASET_DIR)\n'
 if hook:
  tree=ast.parse(text);lines=text.splitlines(keepends=True)
  main=[node for node in tree.body if isinstance(node,ast.If) and isinstance(node.test,ast.Compare) and isinstance(node.test.left,ast.Name) and node.test.left.id=='__name__']
  position=main[0].lineno-1 if main else len(lines);text=''.join(lines[:position]).rstrip()+'\n\n'+hook+'\n'+''.join(lines[position:])
 compile(text,'app.py','exec');return text

def install(target):
 target=Path(target).expanduser().resolve()
 if target==SOURCE or not (target/'app.py').is_file() or not (target/'templates').is_dir() or not (target/'static').is_dir():raise ValueError('Choose your CURRENT working project folder containing app.py, templates and static.')
 text=(target/'app.py').read_text(encoding='utf-8-sig')
 if '/api/verification/status' not in text:raise ValueError('Use your current tested attendance build.')
 files=[(file.relative_to(SOURCE),file.read_bytes()) for folder in ('templates','static') for file in sorted((SOURCE/folder).rglob('*')) if file.is_file()]
 for name in ('students.py','dashboard_analytics.py','cloud_app.py','cloud_store.py','firebase_sync.py','Dockerfile','.dockerignore','.gcloudignore'):
  files.append((Path(name),(SOURCE/name).read_bytes()))
 files.append((Path('app.py'),patch_app(text).encode('utf-8')))
 for relative,content in files:
  if target not in (target/relative).resolve().parents:raise ValueError('A destination is outside the working project.')
 backup=target/'product_backups'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True,exist_ok=False)
 manifest={'target':str(target),'files':[]}
 for relative,content in files:
  path=target/relative;exists=path.is_file()
  if exists:
   old=backup/relative;old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,old)
  manifest['files'].append({'path':relative.as_posix(),'existed':exists,'sha256':hashlib.sha256(content).hexdigest()})
 (backup/'manifest.json').write_text(json.dumps(manifest,indent=2))
 for relative,content in files:
  path=target/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
 print(f'Product update installed: {target}\nBackup: {backup}')
 print('Restart the app and press Ctrl+F5. Management now has a Students menu with clickable profiles.')
 print('Your database, registered faces, model/camera settings and existing research files were not replaced or deleted.')
 return backup

def restore(backup):
 backup=Path(backup).resolve();manifest=json.loads((backup/'manifest.json').read_text());target=Path(manifest['target']).resolve()
 if backup.parent!=target/'product_backups':raise ValueError('Choose the original product_backups timestamp folder.')
 for item in manifest['files']:
  relative=Path(item['path']);file=target/relative
  if relative.is_absolute() or '..' in relative.parts or target not in file.resolve().parents:raise ValueError('Invalid backup path.')
  if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=item['sha256']:raise ValueError(f'{relative} changed after installation; preserve your edits before restoring manually.')
  if item['existed'] and not (backup/relative).is_file():raise ValueError('A backup file is missing.')
 for item in manifest['files']:
  file=target/item['path']
  if item['existed']:shutil.copy2(backup/item['path'],file)
  else:file.unlink()
 print('Previous product files restored. Restart and press Ctrl+F5.')

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--target');parser.add_argument('--restore');args=parser.parse_args()
 if args.restore:restore(args.restore)
 else:install(args.target or input('Paste your CURRENT working project folder path (containing app.py):\n> ').strip().strip('"'))
if __name__=='__main__':
 try:main()
 except Exception as error:print(f'Product update stopped: {error}');raise SystemExit(1)
