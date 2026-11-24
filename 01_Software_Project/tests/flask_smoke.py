"""Flask integration check with real SQLite/auth and simulated camera/model.
Run separately: python tests/flask_smoke.py
"""
import importlib
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[1]

def main():
    original_cwd = os.getcwd()
    previous_credentials = os.environ.pop('FIREBASE_CREDENTIALS_PATH', None)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)/'project'
        shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns('__pycache__'))
        sys.path.insert(0,str(root))
        # Independent synthetic legacy fixture; source repository contains no DB.
        with sqlite3.connect(root/'attendance.db') as fixture:
            fixture.execute('CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,date TEXT NOT NULL,time TEXT NOT NULL)')
            fixture.execute('DROP INDEX IF EXISTS attendance_person_day')
            fixture.execute('DELETE FROM attendance')
            fixture.executemany('INSERT INTO attendance(name,date,time) VALUES(?,?,?)',[('SMOKE_LEGACY','2026-01-01','09:00:00'),('SMOKE_LEGACY','2026-01-01','10:00:00')])
            if fixture.execute("SELECT 1 FROM sqlite_master WHERE name='attendance_duplicate_archive'").fetchone():fixture.execute('DELETE FROM attendance_duplicate_archive')
        class Engine:
            def __init__(self,**kwargs): pass
        class Camera:
            def __init__(self,*args,**kwargs):pass
            def start(self):pass
            def stop(self):pass
        sys.modules['cv2'] = types.SimpleNamespace()
        sys.modules['face_engine'] = types.SimpleNamespace(FaceEngine=Engine)
        sys.modules['liveness'] = types.SimpleNamespace(LivenessDetector=object)
        sys.modules['camera_stream'] = types.SimpleNamespace(CameraStream=Camera,parse_source=lambda s:int(s) if str(s).isdigit() else s)
        application = importlib.import_module('app')
        client=application.app.test_client()
        assert client.get('/login').status_code==200
        assert client.get('/api/sync/status').status_code==302
        assert client.get('/api/verification/status').status_code==302
        assert application.mark_attendance('SMOKE_PERSON') is True
        assert application.mark_attendance('SMOKE_PERSON') is False
        with sqlite3.connect('attendance.db') as connection:
            assert connection.execute('SELECT COUNT(*) FROM (SELECT name,date FROM attendance GROUP BY name,date HAVING COUNT(*)>1)').fetchone()[0]==0
            assert connection.execute('SELECT COUNT(*) FROM attendance_duplicate_archive').fetchone()[0]==1
        with client.session_transaction() as session:
            session['username']='test';session['role']='management'
        for route in ['/', '/mark-attendance','/register','/log','/analytics','/eligibility','/reports','/api/sync/status','/api/verification/status','/api/attendance/eligibility','/api/attendance/eligibility/export','/api/attendance/export']:
            response=client.get(route)
            assert response.status_code==200,(route,response.status_code)
            assert response.headers['X-Attendance-Version']=='2026.11.24-liveness-speed1'
        assert client.get('/liveness-pilot').status_code==404
        assert b'STUDENT DIRECTORY' not in client.get('/').data
        assert client.get('/students').status_code==200
        identifier=hashlib.sha256(b'SMOKE_PERSON').hexdigest()
        assert client.get('/students/'+identifier).status_code==200
        assert client.get('/api/students/'+identifier).get_json()['student']['name']=='SMOKE_PERSON'
        assert b'not an official exam eligibility decision' in client.get('/eligibility').data
        with client.session_transaction() as session:session['role']='security'
        for route in ['/api/sync/status','/analytics']:
            assert client.get(route).status_code==403,route
        assert client.get('/mark-attendance').status_code==200
        application.analysis_status.update('Recognising face - please wait',result='Recognised: Test; liveness not yet verified')
        status=client.get('/api/verification/status')
        assert status.status_code==200
        assert 'liveness not yet verified' in status.get_json()['last_result']
        application.attendance_analysis.close()
        application.stop_sync()
        os.chdir(original_cwd)
    if previous_credentials is not None:os.environ['FIREBASE_CREDENTIALS_PATH']=previous_credentials
    print('PASS: SQLite migration/archive and duplicate prevention; login; management pages/APIs/exports; research routes removed; student directory; role restrictions; build header. Camera and model simulated.')

if __name__=='__main__':main()
