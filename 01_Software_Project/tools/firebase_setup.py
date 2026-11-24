"""Review/import station records and create explicit online accounts in Firestore."""
import argparse
from getpass import getpass
from pathlib import Path
import sqlite3
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from cloud_store import get_store,attendance_key,user_key,normalise_records
from werkzeug.security import generate_password_hash

def inventory(db_path,gallery):
 with sqlite3.connect(Path(db_path).resolve().as_uri()+'?mode=ro',uri=True) as connection:
  raw=[dict(zip(('name','date','time'),row)) for row in connection.execute('SELECT name,date,time FROM attendance')]
 records=normalise_records(raw);names=sorted(path.name for path in Path(gallery).iterdir() if path.is_dir()) if Path(gallery).is_dir() else []
 return records,names

def main():
 parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
 plan=sub.add_parser('review');plan.add_argument('--db',default=str(ROOT/'attendance.db'));plan.add_argument('--gallery',default=str(ROOT/'dataset'))
 upload=sub.add_parser('upload-records');upload.add_argument('--db',default=str(ROOT/'attendance.db'));upload.add_argument('--gallery',default=str(ROOT/'dataset'));upload.add_argument('--project',required=True)
 user=sub.add_parser('create-online-user');user.add_argument('--username',required=True);user.add_argument('--role',choices=['management','security'],default='management');user.add_argument('--project',required=True)
 args=parser.parse_args()
 if args.action in ('review','upload-records'):
  records,names=inventory(args.db,args.gallery);print(f'Valid daily attendance records: {len(records)}; current gallery names: {len(names)}.')
  if args.action=='review':print('Review only. No cloud connection or writes.');return
 store=get_store()
 if store.client.project!=args.project:raise ValueError('Configured Firebase project differs from --project. No data was sent.')
 if args.action=='upload-records':
  # Create-only means an existing cloud record is never silently overwritten.
  from google.api_core.exceptions import AlreadyExists
  created=existing=0
  for row in records:
   try:store.client.collection('attendance').document(attendance_key(row['name'],row['date'])).create(row,timeout=10);created+=1
   except AlreadyExists:existing+=1
  for name in names:store.client.collection('students').document(user_key(name)).set({'name':name,'active':True,'station_id':'local-station'},timeout=10)
  print(f'Firestore {args.project}: created {created} attendance documents; retained {existing} existing documents; published {len(names)} gallery names.')
 elif args.action=='create-online-user':
  args.username=args.username.strip()
  if not args.username.strip() or len(args.username)>100:raise ValueError('Use a nonempty username of at most 100 characters.')
  password=getpass('New ONLINE account password (12+ characters): ')
  if len(password)<12 or password=='ChangeMe123!':raise ValueError('Choose a stronger password with at least 12 characters.')
  if password!=getpass('Confirm password: '):raise ValueError('Passwords do not match.')
  store.client.collection('portal_users').document(user_key(args.username)).create({'username':args.username,'password_hash':generate_password_hash(password),'role':args.role,'enabled':True},timeout=10)
  print('Online account created. No existing account was overwritten. Local accounts were not changed.')
if __name__=='__main__':
 try:main()
 except Exception as error:print(f'Firebase setup stopped ({type(error).__name__}): {error}');raise SystemExit(1)
