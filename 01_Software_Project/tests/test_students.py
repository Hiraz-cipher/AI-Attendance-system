"""Student directory/profile contracts on disposable records and gallery images."""
import csv,hashlib,io
from pathlib import Path
import sqlite3,tempfile,unittest
from flask import Flask
from students import register_students,profile_id

class StudentTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.db=self.root/'attendance.db';self.gallery=self.root/'dataset';self.gallery.mkdir();(self.gallery/'Alex').mkdir();(self.gallery/'New Student').mkdir()
  (self.gallery/'Alex'/'one.jpg').write_bytes(b'local-test-image')
  with sqlite3.connect(self.db) as conn:
   conn.execute('CREATE TABLE attendance(name TEXT,date TEXT,time TEXT)')
   conn.executemany('INSERT INTO attendance VALUES(?,?,?)',[('Alex','2026-11-23','09:00:00'),('Alex','2026-11-24','10:00:00'),('Historical','2026-11-22','11:00:00')])
  self.app=Flask(__name__);self.app.secret_key='test-only';self.app.add_url_rule('/login',endpoint='login',view_func=lambda:'login')
  register_students(self.app,db_path=self.db,dataset_dir=self.gallery);self.client=self.app.test_client()
  with self.client.session_transaction() as s:s['username']='qa';s['role']='management'
  self.id=profile_id('Alex')
 def tearDown(self):self.temp.cleanup()
 def test_directory_current_and_historical_profiles_are_separate(self):
  data=self.client.get('/api/students').get_json();self.assertEqual(data['registered_count'],2);self.assertEqual(data['historical_count'],1)
  people={row['name']:row for row in data['students']};self.assertTrue(people['Alex']['registered']);self.assertFalse(people['Historical']['registered']);self.assertEqual(people['New Student']['recorded_days'],0)
 def test_name_lookup_redirects_to_the_exact_profile(self):
  response=self.client.get('/students/lookup?name=Alex');self.assertEqual(response.status_code,302);self.assertEqual(response.headers['Location'],'/students/'+self.id)
  self.assertEqual(self.client.get('/students/lookup?name=unknown').status_code,404)
 def test_profile_has_actual_details_counts_history_and_coverage(self):
  data=self.client.get('/api/students/'+self.id).get_json();self.assertEqual(data['student']['name'],'Alex');self.assertEqual(data['student']['photo_count'],1);self.assertEqual(data['student']['recorded_days'],2);self.assertEqual(data['student']['coverage_pct'],66.67);self.assertEqual(data['lifetime']['first_checkin']['date'],'2026-11-23');self.assertEqual(data['history'][0]['date'],'2026-11-24')
 def test_filter_changes_history_not_lifetime_and_export_matches(self):
  suffix='?start=2026-11-24&end=2026-11-24';data=self.client.get('/api/students/'+self.id+suffix).get_json();self.assertEqual(data['student']['recorded_days'],1);self.assertEqual(data['lifetime']['recorded_days'],2);self.assertEqual(data['student']['coverage_pct'],100)
  response=self.client.get('/api/students/'+self.id+'/export'+suffix);rows=list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))));self.assertEqual(len(rows),1);self.assertEqual(rows[0]['Date'],'2026-11-24')
 def test_unauthenticated_and_security_cannot_read_profiles_or_photos(self):
  with self.client.session_transaction() as s:s['role']='security'
  for route in ['/api/students','/api/students/'+self.id,'/api/students/'+self.id+'/photos/0','/api/students/'+self.id+'/export']:self.assertEqual(self.client.get(route).status_code,403)
  with self.client.session_transaction() as s:s.clear()
  self.assertEqual(self.client.get('/api/students').status_code,302)
 def test_local_photo_is_protected_and_not_cacheable(self):
  response=self.client.get('/api/students/'+self.id+'/photos/0');self.assertEqual(response.status_code,200);self.assertEqual(response.data,b'local-test-image');self.assertIn('no-store',response.headers['Cache-Control']);self.assertEqual(self.client.get('/api/students/'+self.id+'/photos/8').status_code,404)
 def test_invalid_profile_and_bad_dates_are_refused(self):
  self.assertEqual(self.client.get('/api/students/not-a-valid-id').status_code,404);self.assertEqual(self.client.get('/api/students/'+'a'*64).status_code,404)
  self.assertEqual(self.client.get('/api/students/'+self.id+'?start=bad').status_code,400);self.assertEqual(self.client.get('/api/students/'+self.id+'?start=2026-11-24&end=2026-11-23').status_code,400)
 def test_empty_history_has_no_fabricated_percentage_or_checkin(self):
  data=self.client.get('/api/students/'+self.id+'?start=2026-10-01&end=2026-10-02').get_json();self.assertIsNone(data['student']['coverage_pct']);self.assertIsNone(data['student']['last_checkin']);self.assertEqual(data['history'],[])
 def test_reads_do_not_modify_database_or_gallery(self):
  before=hashlib.sha256(self.db.read_bytes()).hexdigest();photo=(self.gallery/'Alex'/'one.jpg').read_bytes();self.client.get('/api/students/'+self.id);self.client.get('/api/students/'+self.id+'/export');self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),before);self.assertEqual((self.gallery/'Alex'/'one.jpg').read_bytes(),photo)
 def test_external_symlink_photos_are_not_served(self):
  outside=self.root/'outside.jpg';outside.write_bytes(b'private-outside-gallery')
  try:(self.gallery/'Alex'/'two.jpg').symlink_to(outside)
  except OSError:self.skipTest('Symlinks not available')
  data=self.client.get('/api/students/'+self.id).get_json();self.assertEqual(data['student']['photo_count'],1);self.assertEqual(len(data['photos']),1)
 def test_cloud_provider_has_no_local_photo_access(self):
  app=Flask('cloud_students');app.secret_key='test';app.add_url_rule('/login',endpoint='login',view_func=lambda:'login');register_students(app,provider=lambda:([{'name':'Alex','date':'2026-11-24','time':'09:00:00'}],{'Alex'}),metadata_provider=lambda:{'Alex':{'photo_count':5}})
  client=app.test_client()
  with client.session_transaction() as s:s['username']='qa';s['role']='management'
  data=client.get('/api/students/'+self.id).get_json();self.assertEqual(data['student']['photo_count'],5);self.assertEqual(data['photos'],[]);self.assertEqual(data['photo_access'],'station_only');self.assertEqual(client.get('/api/students/'+self.id+'/photos/0').status_code,404)

if __name__=='__main__':unittest.main()
