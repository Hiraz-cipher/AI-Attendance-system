"""Firebase Hosting/Cloud Run portal. Camera capture stays on the local station."""
from collections import Counter,defaultdict
import csv
from datetime import datetime,timedelta
import io
import os
import secrets
from urllib.parse import urlsplit,urljoin
from zoneinfo import ZoneInfo
from flask import Flask,Response,g,jsonify,redirect,render_template,request,send_file,session,url_for
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash
from auth import role_required
from cloud_store import get_store
from dashboard_analytics import register_dashboard


def create_app(store=None,secret=None):
    app=Flask(__name__)
    key=secret or os.environ.get('FLASK_SECRET_KEY')
    if not key or len(key)<32:raise RuntimeError('Set FLASK_SECRET_KEY to a private random value of at least 32 characters.')
    app.config.update(SECRET_KEY=key,SESSION_COOKIE_NAME='__session',SESSION_COOKIE_SECURE=os.environ.get('ATTENDANCE_CLOUD_DEV')!='1',
                      SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',PERMANENT_SESSION_LIFETIME=timedelta(minutes=30))
    def repository():return store if store is not None else get_store()
    def snapshot():
        if not hasattr(g,'attendance_snapshot'):g.attendance_snapshot=repository().snapshot()
        return g.attendance_snapshot
    def today():return datetime.now(ZoneInfo('Asia/Colombo')).date()
    @app.context_processor
    def cloud_context():return {'cloud_mode':True}
    @app.after_request
    def headers(response):
        if not request.path.startswith('/static/'):
            response.headers['Cache-Control']='private, no-store, max-age=0'
        response.headers['X-Content-Type-Options']='nosniff';response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
        return response
    @app.before_request
    def recheck_account():
        if request.endpoint in ('static','login','logout','health'):return
        if 'username' in session:
            user=repository().get_user(session['username'])
            if not user or user.get('enabled') is not True or user.get('role') not in ('management','security'):
                session.clear();return redirect(url_for('login'))
            session['role']=user['role']
    @app.errorhandler(Exception)
    def errors(error):
        if isinstance(error,HTTPException):return error
        app.logger.error('Cloud request failed: %s',type(error).__name__)
        if request.path.startswith('/api/'):return jsonify(error='Cloud data is unavailable. Check Firebase configuration and retry.'),503
        return render_template('cloud_error.html'),503
    @app.route('/healthz')
    def health():return jsonify(status='ok',mode='cloud-dashboard')
    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='POST':
            token=request.form.get('csrf_token','')
            if not token or not secrets.compare_digest(token,session.get('csrf','')):
                return render_template('login.html',error='Please refresh this page and sign in again.',csrf_token=session.setdefault('csrf',secrets.token_urlsafe(24))),400
            username=request.form.get('username','').strip();password=request.form.get('password','')
            if len(username)>100 or len(password)>512:return render_template('login.html',error='Incorrect username or password.',csrf_token=token),400
            if not repository().reserve_login(username,request.remote_addr or 'unknown'):
                return render_template('login.html',error='Too many sign-in attempts. Try again in 15 minutes.',csrf_token=token),429
            user=repository().get_user(username)
            if user and user.get('enabled') is True and user.get('role') in ('management','security') and check_password_hash(user.get('password_hash',''),password):
                session.clear();session.permanent=True;session['username']=username;session['role']=user['role']
                target=request.args.get('next','');parsed=urlsplit(target)
                if target.startswith('/') and not target.startswith('//') and not parsed.netloc and '\\' not in target:return redirect(target)
                return redirect(url_for('index') if user['role']=='management' else url_for('mark_attendance_page'))
            return render_template('login.html',error='Incorrect username or password.',csrf_token=token),401
        token=secrets.token_urlsafe(24);session['csrf']=token
        return render_template('login.html',csrf_token=token)
    @app.route('/logout')
    def logout():session.clear();return redirect(url_for('login'))
    @app.errorhandler(403)
    def forbidden(error):return render_template('403.html'),403
    @app.route('/')
    @role_required('management')
    def index():return render_template('overview.html',active_page='overview')
    @app.route('/analytics')
    @role_required('management')
    def analytics_page():return render_template('analytics.html',active_page='analytics')
    @app.route('/log')
    @role_required('management')
    def log_page():return render_template('log.html',active_page='log')
    @app.route('/reports')
    @role_required('management')
    def reports_page():return render_template('reports.html',active_page='reports')
    @app.route('/eligibility')
    @role_required('management')
    def eligibility_page():return render_template('eligibility.html',active_page='eligibility')
    def station_action(title,path,active):
        base=os.environ.get('ATTENDANCE_STATION_URL','').strip()
        parsed=urlsplit(base);valid=parsed.scheme in ('http','https') and parsed.netloc and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
        station_url=urljoin(base.rstrip('/')+'/',path.lstrip('/')) if valid else None
        return render_template('station_action.html',operation=title,station_url=station_url,active_page=active)
    @app.route('/mark-attendance')
    @role_required('management','security')
    def mark_attendance_page():return station_action('Mark attendance','/mark-attendance','mark')
    @app.route('/register')
    @role_required('management','security')
    def register_page():return station_action('Add student','/register','register')
    @app.route('/video_feed')
    @app.route('/register_feed')
    @app.route('/api/register/capture',methods=['POST'])
    @app.route('/api/register/finish',methods=['POST'])
    @role_required('management','security')
    def station_only():return jsonify(error='This operation runs on the local camera station. Open its configured URL.'),409
    # Endpoint aliases used by existing templates. No camera imports in this service.
    app.add_url_rule('/station-video',endpoint='video_feed',view_func=station_only)
    app.add_url_rule('/station-register-video',endpoint='register_feed',view_func=station_only)
    @app.route('/api/sync/status')
    @role_required('management')
    def cloud_status():return jsonify(enabled=True,pending=None,mode='cloud')
    @app.route('/api/attendance')
    @role_required('management')
    def attendance():
        day=request.args.get('date') or today().isoformat()
        return jsonify([{'name':row['name'],'time':row['time']} for row in reversed(snapshot()[0]) if row['date']==day])
    @app.route('/api/attendance/summary')
    @role_required('management')
    def summary():
        counts=Counter(row['name'] for row in snapshot()[0]);return jsonify([{'name':name,'days':count} for name,count in counts.most_common()])
    @app.route('/api/attendance/stats')
    @role_required('management')
    def stats():
        period=request.args.get('range','today');period=period if period in ('today','week','month') else 'today'
        records,names=snapshot();first=today()-timedelta(days={'today':0,'week':6,'month':29}[period])
        active={row['name'] for row in records if first.isoformat()<=row['date']<=today().isoformat() and row['name'] in names}
        return jsonify(range=period,total_registered=len(names),present_today=len(active),absent_today=len(names)-len(active),attendance_percentage=round(100*len(active)/len(names),1) if names else 0)
    @app.route('/api/attendance/trends')
    @role_required('management')
    def trends():
        counts=Counter(row['date'] for row in snapshot()[0] if (today()-timedelta(days=13)).isoformat()<=row['date']<=today().isoformat())
        return jsonify([{'date':day,'present':count} for day,count in sorted(counts.items())])
    @app.route('/api/attendance/weekday-pattern')
    @role_required('management')
    def weekday_pattern():
        counts=Counter(row['date'] for row in snapshot()[0]);by_day=defaultdict(list)
        for day,count in counts.items():by_day[datetime.fromisoformat(day).weekday()].append(count)
        return jsonify([{'day':label,'average_present':round(sum(by_day[i])/len(by_day[i]),1) if by_day[i] else 0,'sessions_recorded':len(by_day[i])} for i,label in enumerate(['Mon','Tue','Wed','Thu','Fri','Sat','Sun'])])
    def eligibility():
        threshold=request.args.get('threshold',80,type=float)
        if not 0<=threshold<=100:raise ValueError('Threshold out of range')
        records,names=snapshot();days=len({row['date'] for row in records});counts=Counter(row['name'] for row in records)
        rows=[{'name':name,'present_days':counts[name],'total_days':days,'percentage':round(100*counts[name]/days,1) if days else 0,'eligible':(100*counts[name]/days if days else 0)>=threshold} for name in sorted(names)]
        return rows,days,threshold
    @app.route('/api/attendance/eligibility')
    @role_required('management')
    def eligibility_data():
        rows,days,threshold=eligibility();return jsonify(students=rows,total_days=days,threshold=threshold)
    def csv_response(rows,filename):
        stream=io.StringIO(newline='');writer=csv.writer(stream)
        for row in rows:writer.writerow(["'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')) else value for value in row])
        return send_file(io.BytesIO(stream.getvalue().encode('utf-8-sig')),mimetype='text/csv',as_attachment=True,download_name=filename)
    @app.route('/api/attendance/export')
    @role_required('management')
    def export_attendance():
        start,end=request.args.get('start'),request.args.get('end')
        try:
            if start:datetime.fromisoformat(start)
            if end:datetime.fromisoformat(end)
            if start and end and start>end:raise ValueError()
        except ValueError:return jsonify(error='Invalid date range.'),400
        rows=[['Name','Date','Time']]+[[r['name'],r['date'],r['time']] for r in reversed(snapshot()[0]) if (not start or r['date']>=start) and (not end or r['date']<=end)]
        return csv_response(rows,'attendance_export.csv')
    @app.route('/api/attendance/eligibility/export')
    @role_required('management')
    def export_eligibility():
        people,days,threshold=eligibility();rows=[['Name','Present Days','Recorded Dates','Coverage %','Prototype threshold status']]
        rows.extend([[r['name'],r['present_days'],days,r['percentage'],'Meets prototype threshold' if r['eligible'] else 'Below prototype threshold'] for r in people])
        return csv_response(rows,'prototype_threshold.csv')
    from students import register_students
    register_students(app,provider=snapshot,metadata_provider=lambda: repository().student_metadata() if hasattr(repository(),"student_metadata") else {})
    register_dashboard(app,provider=snapshot)
    return app
