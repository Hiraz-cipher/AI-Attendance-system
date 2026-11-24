"""Check the publishable source files for private data/keys before git upload."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
 # In git, inspect only tracked/staged files, so ignored local data can stay local.
 result=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True)
 files=[ROOT/name for name in result.stdout.decode().split('\0') if name] if result.returncode==0 else [p for p in ROOT.rglob('*') if p.is_file()]
 problems=[]
 for file in files:
  relative=file.relative_to(ROOT)
  if any(part in ('.git','__pycache__','.venv','venv') for part in relative.parts):continue
  if file.suffix.lower() in ('.db','.sqlite','.pkl','.joblib','.h5','.pt','.task','.pem','.key') or relative.parts[0]=='dataset' or ('eval_data' in relative.parts):problems.append(str(relative))
  if file.name.startswith('.env') and file.name!='.env.example':problems.append(str(relative))
  if file.suffix in ('.json','.txt','.py','.yaml','.yml','.md','.example'):
   content=file.read_text(encoding='utf-8',errors='ignore')
   if ('-----BEGIN '+'PRIVATE KEY-----') in content or ('-----BEGIN RSA '+'PRIVATE KEY-----') in content:problems.append(str(relative))
 if problems:raise SystemExit('Do not publish private files: '+', '.join(sorted(set(problems))))
 print('Source check passed: no database/gallery/fitted model/private-key files detected in selected source files.')
if __name__=='__main__':main()
