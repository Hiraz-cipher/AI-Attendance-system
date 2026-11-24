"""Cloud service contracts on fake Firestore data. No network or camera access."""
import csv,io,os,sys,unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from cloud_app import create_app
from cloud_store import normalise_records

class FakeStore:
 def __init__(self):
  self.users={'manager':{'username':'manager','role':'management','enabled':True,'password_hash':generate_password_hash('test-only-long-password')},'gate':{'username':'gate','role':'security','enabled':True,'password_hash':generate_password_hash('test-only-long-password')}}
  self.available=True;self.allow_login=True
 def snapshot(self):
  if not self.available:raise RuntimeError('simulated Firestore outage')
  return [{'name':'A','date':'2026-11-24','time':'09:00:00'},{'name':'B','date':'2026-11-23','time':'10:00:00'}],{'A','B','C'}
 def get_user(self,username):return self.users.get(username)
 def reserve_login(self,username,address):return self.allow_login

class CloudTests(unittest.TestCase):
 def setUp(self):
  self.store=FakeStore();self.app=create_app(self.store,secret='x'*48);self.app.testing=True;self.client=self.app.test_client()
 def role(self,username='manager'):
  with self.client.session_transaction() as session:session['username']=username;session['role']=self.store.users[username]['role']
 def login(self,**extra):
  self.client.get('/login')
  with self.client.session_transaction() as session:token=session['csrf']
  return self.client.post('/login',data={'username':'manager','password':'test-only-long-password','csrf_token':token},**extra)
 def test_no_camera_model_imports(self):
  for name in ['cv2','deepface','mediapipe']:self.assertNotIn(name,sys.modules)
 def test_health_login_cookie_and_csrf(self):
  self.assertEqual(self.client.get('/healthz').status_code,200)
  response=self.client.get('/login');self.assertIn('__session=',response.headers['Set-Cookie']);self.assertIn('Secure',response.headers['Set-Cookie']);self.assertIn('HttpOnly',response.headers['Set-Cookie'])
  self.assertEqual(self.client.post('/login',data={'username':'manager','password':'test-only-long-password'}).status_code,400)
  self.assertEqual(self.login().status_code,302)
 def test_bruteforce_reservation_failure_refuses_login(self):
  self.store.allow_login=False;self.assertEqual(self.login().status_code,429)
 def test_management_pages_and_analytics_without_sqlite(self):
  self.role()
  with patch('sqlite3.connect',side_effect=AssertionError('Cloud must not use SQLite')):
   for route in ['/','/analytics','/reports','/log','/eligibility','/api/dashboard/options','/api/dashboard/analysis?start=2026-11-23&end=2026-11-24','/api/attendance/stats','/api/attendance/trends','/api/attendance/summary','/api/attendance/weekday-pattern','/api/attendance/eligibility']:
    self.assertEqual(self.client.get(route).status_code,200,route)
  data=self.client.get('/api/dashboard/analysis?start=2026-11-23&end=2026-11-24').get_json();self.assertEqual(data['summary']['checkins'],2);self.assertEqual(data['summary']['recorded_date_coverage_pct'],33.33)
 def test_security_restricted_and_station_actions_explicit(self):
  self.role('gate');self.assertEqual(self.client.get('/analytics').status_code,403)
  for route in ['/mark-attendance','/register']:
   response=self.client.get(route);self.assertEqual(response.status_code,200);self.assertIn(b'local camera station',response.data.lower())
  self.assertEqual(self.client.post('/api/register/capture',json={'name':'A'}).status_code,409)
 def test_station_link_is_configuration_not_camera_capture(self):
  self.role()
  with patch.dict(os.environ,{'ATTENDANCE_STATION_URL':'http://127.0.0.1:5000'}):
   self.assertIn(b'http://127.0.0.1:5000/register',self.client.get('/register').data)
  with patch.dict(os.environ,{'ATTENDANCE_STATION_URL':'javascript:alert(1)'}):self.assertNotIn(b'javascript:alert',self.client.get('/register').data)
 def test_csv_filters_and_no_store_cache(self):
  self.role();response=self.client.get('/api/attendance/export?start=2026-11-24&end=2026-11-24');rows=list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))));self.assertEqual(len(rows),1);self.assertEqual(rows[0]['Name'],'A');self.assertIn('no-store',response.headers['Cache-Control'])
 def test_disabled_account_revokes_existing_session(self):
  self.role();self.store.users['manager']['enabled']=False;self.assertEqual(self.client.get('/analytics').status_code,302)
 def test_data_outage_fails_closed(self):
  self.role();self.store.available=False;response=self.client.get('/api/dashboard/options');self.assertEqual(response.status_code,503);self.assertNotIn(b'simulated Firestore outage',response.data)
 def test_external_redirect_is_not_followed(self):
  self.client.get('/login')
  with self.client.session_transaction() as session:token=session['csrf']
  response=self.client.post('/login?next=https://example.org',data={'username':'manager','password':'test-only-long-password','csrf_token':token});self.assertEqual(response.headers['Location'],'/')
 def test_record_validation_and_duplicate_retry_keys(self):
  rows=normalise_records([{'name':'A','date':'2026-11-24','time':'11:00:00'},{'name':'A','date':'2026-11-24','time':'09:00:00'},{'name':'X','date':'bad','time':'10:00:00'}]);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['time'],'09:00:00')

if __name__=='__main__':unittest.main()
