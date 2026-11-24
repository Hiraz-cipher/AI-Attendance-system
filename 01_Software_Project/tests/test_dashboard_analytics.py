"""Hand-calculated analytics and integration checks using disposable SQLite data."""
import csv
from datetime import date,timedelta
import hashlib
import importlib.util
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
# On the working project, auth.py is beside the extension. For this test bundle,
# run with PYTHONPATH pointing at the working project when necessary.
sys.path.insert(0,str(ROOT))
from flask import Flask
from dashboard_analytics import register_dashboard

class AnalyticsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name);self.db=root/'attendance.db';self.gallery=root/'dataset';self.gallery.mkdir()
  for name in ['A','B','C']:(self.gallery/name).mkdir()
  with sqlite3.connect(self.db) as conn:
   conn.execute('CREATE TABLE attendance(name TEXT,date TEXT,time TEXT)')
   conn.executemany('INSERT INTO attendance VALUES(?,?,?)',[
    ('A','2026-11-02','09:00:00'),('B','2026-11-02','10:00:00'),('A','2026-11-03','09:30:00'),('B','2026-11-04','12:00:00'),
    ('A','2026-10-30','09:00:00'),('Historical','2026-10-01','08:00:00')])
  self.app=Flask(__name__);self.app.secret_key='disposable-test-secret';self.app.add_url_rule('/login',endpoint='login',view_func=lambda:'login')
  register_dashboard(self.app,db_path=self.db,dataset_dir=self.gallery);self.client=self.app.test_client()
  with self.client.session_transaction() as s:s['username']='qa';s['role']='management'
  self.query='/api/dashboard/analysis?start=2026-11-02&end=2026-11-04'
 def tearDown(self):self.temp.cleanup()
 def get(self,suffix=''):return self.client.get(self.query+suffix).get_json()
 def test_totals_and_denominators_match_hand_calculation(self):
  data=self.get();s=data['summary'];self.assertEqual(s['checkins'],4);self.assertEqual(s['selected_people'],4);self.assertEqual(s['active_people'],2);self.assertEqual(s['recorded_dates'],3);self.assertEqual(s['no_checkin_people'],2);self.assertEqual(s['recorded_date_coverage_pct'],33.33)
  self.assertEqual(s['mean_checkins_per_recorded_date'],1.33);self.assertEqual(data['comparison']['summary']['checkins'],1);self.assertEqual(data['comparison']['checkin_change_pct'],300)
 def test_student_time_weekday_filters_apply_consistently(self):
  data=self.get('&student=A&weekday=0&weekday=1&time_from=09:00&time_to=09:30')
  self.assertEqual(data['summary']['checkins'],2);self.assertEqual(data['summary']['recorded_dates'],2)
  self.assertEqual(data['summary']['recorded_date_coverage_pct'],100);self.assertEqual(sum(r['checkins'] for r in data['trend']),2)
  self.assertEqual(sum(r['checkins'] for r in data['hours']),2);self.assertTrue(all(r['name']=='A' for r in data['records']))
 def test_student_and_time_filters_do_not_hide_campus_recorded_dates(self):
  data=self.get('&student=A&time_from=09:00&time_to=09:30');self.assertEqual(data['summary']['recorded_dates'],3);self.assertEqual(data['people'][0]['recorded_date_coverage_pct'],66.67)
 def test_week_month_and_unique_people_are_distinct(self):
  data=self.get('&group=week');self.assertEqual(data['trend'],[{'period':'2026-11-02','checkins':4,'active_people':2}]);self.assertEqual(self.get('&group=month')['trend'][0]['period'],'2026-11')
 def test_zero_baseline_and_empty_period_do_not_fabricate_rate(self):
  data=self.client.get('/api/dashboard/analysis?start=2026-11-05&end=2026-11-05').get_json()
  self.assertIsNone(data['summary']['recorded_date_coverage_pct']);self.assertIsNone(data['people'][0]['meets_threshold']);self.assertEqual(data['summary']['checkins'],0)
  data=self.get('&weekday=1');self.assertIsNone(data['comparison']['checkin_change_pct'])
 def test_options_include_gallery_zero_checkins_and_historical_names(self):
  opts=self.client.get('/api/dashboard/options').get_json();people={row['name']:row['registered'] for row in opts['students']};self.assertTrue(people['C']);self.assertFalse(people['Historical'])
 def test_csv_matches_global_filters_and_has_no_preview_limit(self):
  response=self.client.get('/api/dashboard/export?start=2026-11-02&end=2026-11-04&student=A')
  rows=list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))));self.assertEqual(len(rows),2);self.assertTrue(all(row['Name']=='A' for row in rows));self.assertIn('attachment',response.headers['Content-Disposition'])
 def test_export_includes_all_records_when_preview_is_capped(self):
  first=date(2025,1,1)
  with sqlite3.connect(self.db) as conn:
   conn.executemany('INSERT INTO attendance VALUES(?,?,?)',[('A',(first+timedelta(days=i)).isoformat(),'09:00:00') for i in range(201)])
  suffix='?start=2025-01-01&end=2025-07-20'
  data=self.client.get('/api/dashboard/analysis'+suffix).get_json()
  self.assertEqual(data['records_total'],201);self.assertEqual(len(data['records']),200)
  rows=list(csv.DictReader(io.StringIO(self.client.get('/api/dashboard/export'+suffix).data.decode('utf-8-sig'))))
  self.assertEqual(len(rows),201)
 def test_invalid_filters_are_rejected(self):
  for suffix in ['&group=bad','&weekday=8','&student=not-a-person','&threshold=NaN','&time_from=12:00&time_to=09:00','&time_from=9:00']:
   self.assertEqual(self.client.get(self.query+suffix).status_code,400,suffix)
  self.assertEqual(self.client.get('/api/dashboard/analysis?start=2026-11-24&end=2026-10-24').status_code,400)
  self.assertEqual(self.client.get('/api/dashboard/analysis?start=0001-01-01&end=0001-01-01').status_code,400)
 def test_management_only_and_no_authentication_redirect(self):
  with self.client.session_transaction() as s:s['role']='security'
  for route in ['/api/dashboard/options','/api/dashboard/analysis','/api/dashboard/export']:self.assertEqual(self.client.get(route).status_code,403)
  with self.client.session_transaction() as s:s.clear()
  self.assertEqual(self.client.get('/api/dashboard/analysis').status_code,302)
 def test_duplicate_rows_are_not_double_counted_and_reads_do_not_mutate(self):
  with sqlite3.connect(self.db) as conn:conn.execute('INSERT INTO attendance VALUES(?,?,?)',('A','2026-11-02','11:00:00'))
  before=hashlib.sha256(self.db.read_bytes()).hexdigest();data=self.get();self.assertEqual(data['summary']['checkins'],4);self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),before)
 def test_bad_historical_rows_are_reported_not_used(self):
  with sqlite3.connect(self.db) as conn:conn.executemany('INSERT INTO attendance VALUES(?,?,?)',[('bad','not-date','10:00:00'),('bad2','2026-11-03','bad-clock')])
  data=self.get();self.assertEqual(data['skipped_invalid_rows'],2);self.assertEqual(data['summary']['checkins'],4)
 def test_csv_formula_text_is_neutralised(self):
  with sqlite3.connect(self.db) as conn:conn.execute('INSERT INTO attendance VALUES(?,?,?)',('=2+2','2026-11-02','08:00:00'))
  response=self.client.get('/api/dashboard/export?start=2026-11-02&end=2026-11-04');self.assertIn("'=2+2",response.data.decode('utf-8-sig'))

if __name__=='__main__':unittest.main()
