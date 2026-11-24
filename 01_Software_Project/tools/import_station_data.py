"""Copy current private laptop data into this clean source tree; no cloud upload."""
from pathlib import Path
import argparse
import shutil
import sqlite3
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--from-project');args=parser.parse_args();source=Path(args.from_project or input('Paste your CURRENT working project folder path (containing app.py):\n> ').strip().strip('"')).expanduser().resolve()
 if source==ROOT or not (source/'app.py').exists():raise ValueError('Choose the OLD working project folder, not this clean folder.')
 if (ROOT/'attendance.db').exists() or (ROOT/'dataset').exists():raise ValueError('Private data already exists here. Keep a backup and use a fresh extraction instead of overwriting it.')
 if not (source/'attendance.db').is_file() or not (source/'dataset').is_dir():raise ValueError('The source needs both attendance.db and dataset/.')
 # SQLite backup captures a consistent database, including committed WAL content.
 with sqlite3.connect((source/'attendance.db').as_uri()+'?mode=ro',uri=True) as old:
  with sqlite3.connect(ROOT/'attendance.db') as new:old.backup(new)
 shutil.copytree(source/'dataset',ROOT/'dataset')
 if (source/'face_landmarker.task').exists():shutil.copy2(source/'face_landmarker.task',ROOT/'face_landmarker.task')
 print('Copied your current accounts, attendance, gallery locally. Nothing was uploaded.')
if __name__=='__main__':
 try:main()
 except Exception as error:print(f'Import stopped: {error}');raise SystemExit(1)
