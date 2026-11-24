"""Refuse staged/tracked private artifacts in this two-folder Git repository."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2]
r=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True,text=True)
if r.returncode:raise SystemExit('Initialise Git and stage the source first, then run this check.')
problems=[]
private_dirs={'dataset','eval_data','results','Evidence','evidence','Rerun_Results','Report_Drafts','Archive','trained_models','product_backups','ui_backups','dashboard_backups'}
for name in r.stdout.split('\0'):
 if not name:continue
 p=Path(name);low=p.name.lower()
 if private_dirs.intersection(p.parts) or p.suffix.lower() in {'.db','.pkl','.joblib','.h5','.hdf5','.pt','.task','.pem','.key','.mp4','.avi'} or '.sqlite' in low or '.db-' in low or (low.startswith('.env') and low!='.env.example') or any(x in low for x in ('service-account','serviceaccount','firebase-adminsdk','credentials')) or low=='attendance.csv':problems.append(name);continue
 file=ROOT/p
 if file.is_file() and file.suffix.lower() in {'.json','.txt','.py','.md','.yaml','.yml','.example'}:
  content=file.read_text(errors='ignore')
  if ('-----BEGIN '+'PRIVATE KEY-----') in content or ('-----BEGIN RSA '+'PRIVATE KEY-----') in content:problems.append(name)
if problems:raise SystemExit('Do not publish these private files: '+', '.join(sorted(set(problems))))
print('GitHub check passed: tracked/staged source excludes private data and keys.')
