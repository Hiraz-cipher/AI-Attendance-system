"""Start the unchanged local camera app with external Firestore configuration."""
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
project=input('Firebase project ID: ').strip()
credentials=Path(input('Full path to the PRIVATE service-account JSON (kept outside this project): ').strip().strip('"')).expanduser().resolve()
if not project or not credentials.is_file():raise SystemExit('A project ID and existing external credentials file are required.')
if ROOT==credentials.parent or ROOT in credentials.parents:raise SystemExit('Move the credentials file OUTSIDE this source project before continuing.')
env=os.environ.copy();env['FIREBASE_PROJECT_ID']=project;env['FIREBASE_CREDENTIALS_PATH']=str(credentials);env.setdefault('TF_USE_LEGACY_KERAS','1')
raise SystemExit(subprocess.call([sys.executable,str(ROOT/'app.py')],cwd=ROOT,env=env))
