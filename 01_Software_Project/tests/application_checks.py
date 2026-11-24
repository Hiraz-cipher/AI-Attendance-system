"""Reproducible product application checks. All mutations occur in a disposable copy.
Camera, face recognition, landmarks and Firestore transport are simulated.
SQLite, Flask routes, roles, password hashing and export logic are real.
"""
from pathlib import Path
import contextlib,io,json,os,shutil,sqlite3,sys,tempfile,types
from datetime import datetime,timedelta
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RESULTS=[]

def check(code,scope,function):
    try:
        detail=function()
        RESULTS.append({'id':code,'outcome':'pass','scope':scope,'detail':detail})
    except Exception as error:
        RESULTS.append({'id':code,'outcome':'fail','scope':scope,'detail':f'{type(error).__name__}: {error}'})

def main():
    old_cwd=Path.cwd()
    credentials=os.environ.pop('FIREBASE_CREDENTIALS_PATH',None)
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)/'project';shutil.copytree(ROOT,root,ignore=shutil.ignore_patterns('__pycache__'))
        sys.path.insert(0,str(root))
        class Camera:
            available=True
            def __init__(self,*args,**kwargs):pass
            def start(self):pass
            def stop(self):pass
            def get_frame(self):return np.zeros((200,200,3),dtype=np.uint8) if self.available else None
            def get_frame_since(self,stamp):return self.get_frame(),(stamp or 0)+1
            def is_open(self):return self.available
        class Engine:
            name='qa_person';faces=[(1,1,150,150)];last_error=None
            def __init__(self,**kwargs):pass
            def detect_faces(self,frame):return self.faces
            def identify(self,roi):return self.name
            def rebuild_embeddings(self):return True
        class Liveness:
            live=False
            def __init__(self,*args,**kwargs):pass
            def process(self,frame):return {'face_found':True,'is_live':self.live}
            def reset(self):pass
            def close(self):pass
        def imwrite(path,frame):Path(path).write_bytes(b'simulated-image');return True
        cv=types.SimpleNamespace(putText=lambda *a:None,rectangle=lambda *a:None,resize=lambda frame,*args:frame,
                                 FONT_HERSHEY_SIMPLEX=0,IMWRITE_JPEG_QUALITY=1,imencode=lambda *a:(True,np.array([1,2,3],dtype=np.uint8)),imwrite=imwrite)
        sys.modules['cv2']=cv
        sys.modules['face_engine']=types.SimpleNamespace(FaceEngine=Engine)
        sys.modules['liveness']=types.SimpleNamespace(LivenessDetector=Liveness)
        sys.modules['camera_stream']=types.SimpleNamespace(CameraStream=Camera,parse_source=lambda s:int(s) if str(s).isdigit() else s)
        import app,auth,manage_users,firebase_sync
        client=app.app.test_client();app.RECOGNITION_INTERVAL=0
        # Synthetic accounts only; no existing password is read or changed.
        with contextlib.redirect_stdout(io.StringIO()):
            manage_users.add_user('qa_manager','test-only-password','management')
            manage_users.add_user('qa_gate','test-only-password','security')
        def role(value):
            with client.session_transaction() as sess:sess.clear();sess['username']='qa_'+value;sess['role']=value
        def db(sql,args=()):
            with sqlite3.connect(app.DB_FILE) as c:return c.execute(sql,args).fetchall()
        def assert_equal(a,b):
            assert a==b,(a,b)
        def login_management():
            response=client.post('/login',data={'username':'qa_manager','password':'test-only-password'})
            assert_equal(response.status_code,302);assert_equal(response.headers['Location'],'/')
            return 'Valid management login created a session and redirected to the overview.'
        check('A1','Flask/auth',login_management)
        def login_security():
            client.get('/logout');response=client.post('/login',data={'username':'qa_gate','password':'test-only-password'})
            assert_equal(response.status_code,302);assert '/mark-attendance' in response.headers['Location']
            assert_equal(client.get('/register').status_code,200)
            return 'Security login redirected to attendance; registration route is accessible as specified in the report.'
        check('A2','Flask/auth',login_security)
        def bad_password():
            client.get('/logout');r=client.post('/login',data={'username':'qa_manager','password':'wrong'})
            assert b'Incorrect username or password' in r.data
            with client.session_transaction() as sess:assert 'username' not in sess
            return 'Incorrect password rejected without an authenticated session.'
        check('A3','Flask/auth',bad_password)
        def bad_username():
            r=client.post('/login',data={'username':'qa_missing','password':'wrong'})
            assert b'Incorrect username or password' in r.data
            return 'Unknown account rejected with the same visible error wording.'
        check('A4','Flask/auth',bad_username)
        def no_session():
            r=client.get('/analytics');assert_equal(r.status_code,302);assert '/login?next=' in r.headers['Location']
            return 'Unauthenticated analytics request redirects to login with next path.'
        check('A5','Flask/auth',no_session)
        def role_denied():
            role('security');assert_equal(client.get('/analytics').status_code,403)
            assert_equal(client.get('/api/attendance/export').status_code,403)
            return 'Security role receives HTTP 403 for management analytics and exports.'
        check('A6','Flask/auth',role_denied)
        def hashes():
            hashed=db('SELECT password_hash FROM users WHERE username=?',('qa_manager',))[0][0]
            assert hashed!='test-only-password';assert auth.check_password_hash(hashed,'test-only-password')
            return 'Synthetic account stored a verifying password hash, not its plaintext test password.'
        check('A7','SQLite/auth',hashes)
        def logout():
            role('management');assert_equal(client.get('/logout').status_code,302);assert_equal(client.get('/analytics').status_code,302)
            return 'Logout removes access; next protected request redirects. Browser Back/cache behaviour was not executed.'
        check('A8','Flask/auth; browser cache pending',logout)
        def account_tools():
            with contextlib.redirect_stdout(io.StringIO()):
                manage_users.add_user('qa_temporary','first-test-password','security')
                manage_users.list_users();manage_users.change_password('qa_temporary','second-test-password')
                assert auth.verify_login('qa_temporary','second-test-password')=='security'
                assert auth.verify_login('qa_temporary','first-test-password') is None
                manage_users.delete_user('qa_temporary')
            assert not db('SELECT 1 FROM users WHERE username=?',('qa_temporary',))
            return 'Account add/list/password-change/delete functions completed on a temporary account.'
        check('A9','SQLite/account utilities',account_tools)
        def duplicate_user():
            before=db('SELECT password_hash FROM users WHERE username=?',('qa_gate',))
            with contextlib.redirect_stdout(io.StringIO()):manage_users.add_user('qa_gate','another-test-password','management')
            assert_equal(db('SELECT password_hash FROM users WHERE username=?',('qa_gate',)),before)
            return 'Duplicate account refused; original account/hash unchanged.'
        check('A10','SQLite/account utilities',duplicate_user)
        role('management')
        def short_registration():
            target=Path(app.DATASET_DIR)/'qa_short';target.mkdir(parents=True,exist_ok=True)
            for i in range(3):(target/f'{i}.jpg').write_bytes(b'simulated')
            assert_equal(client.post('/api/register/finish',json={'name':'qa_short'}).status_code,400)
            return 'Server refused saving a registration with only three images; browser button behaviour remains a UI check.'
        check('B1','Registration API',short_registration)
        def empty_name():
            assert_equal(client.post('/api/register/capture',json={'name':''}).status_code,400)
            return 'Capture API rejects an empty student name.'
        check('B2','Registration API',empty_name)
        def no_face():
            app.engine.faces=[]
            response=client.post('/api/register/capture',json={'name':'qa_no_face'})
            assert_equal(response.status_code,422)
            assert not (Path(app.DATASET_DIR)/'qa_no_face').exists()
            app.engine.faces=[(1,1,150,150)]
            return 'With a simulated empty detector result, capture was refused and no student folder was created.'
        check('B3','Registration API; detector simulated',no_face)
        def registration():
            for _ in range(5):assert_equal(client.post('/api/register/capture',json={'name':'qa_registered'}).status_code,200)
            response=client.post('/api/register/finish',json={'name':'qa_registered'})
            assert_equal(response.status_code,200)
            assert_equal(len(list((Path(app.DATASET_DIR)/'qa_registered').glob('*.jpg'))),5)
            return 'Five simulated captures were saved; completion invoked the embedding-refresh interface. Actual CNN recognition was not exercised.'
        check('B4','Registration API; camera/embedding refresh simulated',registration)
        # Exercise the actual attendance generator/verification guard; only sensors/models are fake.
        def clear_attendance():
            with sqlite3.connect(app.DB_FILE) as connection:
                connection.execute('DELETE FROM sync_outbox');connection.execute('DELETE FROM attendance')
        def stream_steps(name,live,steps):
            app.engine.name=name;Liveness.live=live
            stream=app.generate_analysis_frames()
            try:
                for _ in range(steps):next(stream)
            finally:stream.close()
        def unknown():
            clear_attendance();stream_steps(None,True,3)
            assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
            return 'Simulated unknown recognition could not create attendance. Real unknown-person rejection remains pending.'
        check('B7','Attendance gate; recognition/liveness simulated',unknown)
        def not_live():
            clear_attendance();stream_steps('qa_person',False,3)
            assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
            return 'Recognised identity with simulated non-live verdict produced no row.'
        check('B8','Attendance gate; recognition/liveness simulated',not_live)
        def verified():
            clear_attendance();stream_steps('qa_person',True,3)
            assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],1)
            assert_equal(len(client.get('/api/attendance').get_json()),1)
            return 'Recognised identity with fresh simulated liveness inserted one row visible through the attendance API.'
        check('B9','Attendance gate; recognition/liveness simulated',verified)
        def duplicates():
            assert_equal(app.mark_attendance('qa_person'),False)
            assert_equal(app.mark_attendance('qa_person'),False)
            assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],1)
            assert_equal(db('SELECT COUNT(*) FROM sync_outbox')[0][0],1)
            return 'Repeated same-day marking retained one attendance row and one pending cloud event.'
        check('B11','Actual SQLite duplicate constraint',duplicates)
        # Additional speed-regression cases: virtual clock and simulated sensors.
        # These measure scheduling behavior, NOT physical inference latency.
        from unittest.mock import patch
        def speed_scenario(scenario):
            clear_attendance()
            clock={'now':100.0};calls=[];instances=[]
            class LiveFrames:
                def __init__(self):self.live=True;self.frames=0;instances.append(self)
                def process(self,frame):
                    self.frames+=1
                    return {'face_found':True,'is_live':self.live}
                def reset(self):self.live=False
                def close(self):pass
            def identify(roi):calls.append(clock['now']);return app.engine.name
            with patch.object(app,'time',types.SimpleNamespace(monotonic=lambda:clock['now'],sleep=lambda _:None)), \
                 patch.object(app,'LivenessDetector',LiveFrames), \
                 patch.object(app.engine,'identify',identify), \
                 patch.object(app.cv2,'imencode',side_effect=AssertionError('Unused analysis JPEG must not be encoded')):
                app.RECOGNITION_INTERVAL=2.0
                app.engine.faces=[(1,1,150,150)];app.engine.name='qa_person'
                stream=app.generate_analysis_frames()
                try:scenario(stream,clock,calls,instances)
                finally:stream.close();app.RECOGNITION_INTERVAL=0
            return db('SELECT name FROM attendance ORDER BY name')
        def speed_wait():
            def scenario(stream,clock,calls,instances):
                next(stream)
                assert_equal(len(calls),1)
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
                # First identity clears pre-existing liveness; keep processing
                # 250 frames across 5 seconds without repeatedly blocking on CNN.
                for i in range(250):
                    clock['now']=100+(i+1)*0.02;next(stream)
                assert_equal(len(calls),1)
                assert_equal(instances[0].frames,251)
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
            assert_equal(speed_scenario(scenario),[])
            return 'Virtual 5-second wait processed 251 liveness frames with one initial recognition, zero attendance and no analysis JPEG. Hardware/model simulated; not an FPS measurement.'
        check('P1','Actual generator; virtual clock and simulated sensors',speed_wait)
        def speed_immediate():
            def scenario(stream,clock,calls,instances):
                next(stream)
                clock['now']=100.1;instances[0].live=True;next(stream)
                assert_equal(calls,[100.0,100.1])
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],1)
                # Successful verification retains normal cooldown, avoiding a
                # new expensive identity inference on every subsequent frame.
                clock['now']=100.2;next(stream);assert_equal(len(calls),2)
            assert_equal(speed_scenario(scenario),[('qa_person',)])
            return 'Fresh simulated liveness triggered identity confirmation after 0.1 virtual seconds, bypassing the old 2-second cooldown; one real SQLite row. Not physical latency.'
        check('P2','Actual generator/SQLite; virtual clock and simulated sensors',speed_immediate)
        def speed_identity_change():
            def scenario(stream,clock,calls,instances):
                next(stream)
                app.engine.name='qa_second';clock['now']=100.1;instances[0].live=True;next(stream)
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
                assert not instances[0].live  # changed identity invalidated blink
                clock['now']=100.2;next(stream);assert_equal(len(calls),2)
                instances[0].live=True;clock['now']=100.3;next(stream)
                assert_equal(db('SELECT name FROM attendance'),[('qa_second',)])
            assert_equal(speed_scenario(scenario),[('qa_second',)])
            return 'A changed recognised identity could not reuse previous liveness; only a new signal plus another identity confirmation inserted the second identity. Simulated sensors.'
        check('P3','Actual generator/guard/SQLite; simulated identity swap',speed_identity_change)
        def speed_absence_unknown():
            def scenario(stream,clock,calls,instances):
                next(stream);count=instances[0].frames
                for faces in [[],[(1,1,100,100),(110,1,90,100)]]:
                    app.engine.faces=faces;instances[0].live=True;clock['now']+=.05;next(stream)
                    assert_equal(instances[0].frames,count)  # no landmark pass
                    assert not instances[0].live
                app.engine.faces=[(1,1,150,150)];clock['now']+=.05;next(stream)
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
                app.engine.name=None;instances[0].live=True;clock['now']+=.05;next(stream)
                assert_equal(db('SELECT COUNT(*) FROM attendance')[0][0],0)
                assert 'Unknown' in app.analysis_status.snapshot()['last_result']
            assert_equal(speed_scenario(scenario),[])
            return 'No/multiple faces skipped landmark work and reset evidence; a returning face needed fresh verification and a simulated unknown could not log attendance.'
        check('P4','Actual generator/guard/SQLite; simulated absence/multiple/unknown',speed_absence_unknown)

        # Populate deterministic synthetic records for reporting checks.
        clear_attendance()
        for entry in Path(app.DATASET_DIR).iterdir():
            if entry.is_dir():shutil.rmtree(entry)
        for person in ['qa_A','qa_B']:(Path(app.DATASET_DIR)/person).mkdir()
        today=datetime.now()
        from storage import record
        for person,days in [('qa_A',0),('qa_A',1),('qa_B',10),('qa_B',40)]:record(app.DB_FILE,person,today-timedelta(days=days))
        def date_filter():
            requested=(today-timedelta(days=10)).strftime('%Y-%m-%d')
            rows=client.get('/api/attendance?date='+requested).get_json()
            assert_equal([r['name'] for r in rows],['qa_B'])
            return 'Attendance API returned only the requested historical date; browser polling-stop behaviour remains pending.'
        check('C1','Reporting API',date_filter)
        def csv_all():
            import csv
            response=client.get('/api/attendance/export');rows=list(csv.reader(io.StringIO(response.data.decode())))
            assert_equal(len(rows),5);assert 'attachment' in response.headers['Content-Disposition']
            return 'Full-history CSV response contained four records plus header and attachment disposition.'
        check('C3','Reporting API/CSV',csv_all)
        def csv_range():
            import csv
            start=(today-timedelta(days=10)).strftime('%Y-%m-%d');end=today.strftime('%Y-%m-%d')
            rows=list(csv.reader(io.StringIO(client.get('/api/attendance/export?start='+start+'&end='+end).data.decode())))
            assert_equal(len(rows),4);assert_equal({r[1] for r in rows[1:]},{start,end,(today-timedelta(days=1)).strftime('%Y-%m-%d')})
            return 'CSV included both date endpoints and excluded the older synthetic record.'
        check('C4','Reporting API/CSV',csv_range)
        def threshold():
            low=client.get('/api/attendance/eligibility?threshold=50').get_json()
            high=client.get('/api/attendance/eligibility?threshold=80').get_json()
            assert_equal(low['total_days'],4)
            assert all(r['percentage']==50 and r['eligible'] for r in low['students'])
            assert not any(r['eligible'] for r in high['students'])
            return 'Recorded-date percentages matched hand calculation (2/4=50%); changing threshold changed flags. This is not scheduled-class eligibility.'
        check('C5','Eligibility API',threshold)
        def eligibility_csv():
            response=client.get('/api/attendance/eligibility/export?threshold=50')
            assert b'50.0%' in response.data;assert b'Meets prototype threshold' in response.data
            return 'Export reflected the requested 50% prototype threshold and matching classification.'
        check('C6','Eligibility API/CSV',eligibility_csv)
        def stats():
            rows=[client.get('/api/attendance/stats?range='+r).get_json() for r in ['today','week','month']]
            assert_equal([r['range'] for r in rows],['today','week','month'])
            assert_equal([r['present_today'] for r in rows],[1,1,2])
            return 'Today/week/month API ranges returned expected distinct-person counts (1,1,2). Visual labels were not browser-tested.'
        check('C7','Dashboard API',stats)
        def charts():
            for route in ['/api/attendance/trends','/api/attendance/summary','/api/attendance/weekday-pattern']:
                response=client.get(route);assert_equal(response.status_code,200);assert response.get_json()
            return 'Trend, per-person and weekday endpoints returned data. Chart rendering/refresh still needs browser verification.'
        check('C8','Chart data APIs only',charts)
        def no_cloud():
            assert not firebase_sync.FIREBASE_ENABLED
            assert app.mark_attendance('qa_offline')
            assert client.get('/api/sync/status').get_json()['pending']>0
            return 'Without configured credentials, local marking and the persistent upload queue remained available.'
        check('C10','SQLite/outbox; no live cloud',no_cloud)
        def cloud_transport():
            events={}
            class Document:
                def __init__(self,key):self.key=key
                def set(self,data,timeout=None):events[self.key]=data
            class Collection:
                def document(self,key):return Document(key)
            class Cloud:
                def collection(self,name):assert_equal(name,'attendance');return Collection()
            firebase_sync._db=Cloud()
            from storage import drain
            drain(app.DB_FILE,firebase_sync._send);drain(app.DB_FILE,firebase_sync._send)
            assert events and all('_' in key for key in events)
            assert_equal(db('SELECT COUNT(*) FROM sync_outbox')[0][0],0)
            return 'A simulated Firestore client received idempotent name_date documents and the queue drained. Real Firestore delivery remains unverified.'
        check('C11','Simulated cloud transport',cloud_transport)
        def missing_camera():
            Camera.available=False
            assert_equal(client.get('/').status_code,200)
            stream=app.generate_frames()
            try:assert next(stream).startswith(b'--frame')
            finally:stream.close()
            Camera.available=True
            return 'Simulated missing camera left dashboard available and returned a placeholder stream; physical disconnect remains pending.'
        check('C12','Flask; camera simulated',missing_camera)
        def name_escaping():
            with client.session_transaction() as session:session['username']='<script>example</script>'
            response=client.get('/')
            assert b'&lt;script&gt;example&lt;/script&gt;' in response.data
            assert_equal(app._safe_student_dirname('../../<script>example</script>'),'scriptexamplescript')
            return 'Jinja escaped a synthetic markup username; registration sanitisation removed path/markup characters. Full dynamic-table XSS UI test remains pending.'
        check('C13','Template/validation; browser execution pending',name_escaping)
        app.attendance_analysis.close();app.stop_sync()
        if app.attendance_analysis._thread:app.attendance_analysis._thread.join(2)
        os.chdir(old_cwd)
    if credentials is not None:os.environ['FIREBASE_CREDENTIALS_PATH']=credentials
    target=ROOT/'test_results';target.mkdir(exist_ok=True)
    result={'build':'2026.11.24-liveness-speed1','date':'2026-11-24','method':'Flask/SQLite tests on disposable synthetic data; camera/model/liveness/cloud transport simulated where stated','results':RESULTS}
    (target/'automated_test_results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    if any(r['outcome']=='fail' for r in RESULTS):raise SystemExit(1)

if __name__=='__main__':main()
