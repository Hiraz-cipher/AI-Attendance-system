"""Management-only student directory/profiles over existing attendance/gallery facts."""
import csv
from datetime import date,datetime,timedelta
import hashlib
import io
from pathlib import Path
import re
import sqlite3
from flask import Blueprint,abort,jsonify,render_template,request,send_file,redirect,url_for
from auth import role_required
from dashboard_analytics import read_records,roster_names

IMAGE_EXTENSIONS={'.jpg','.jpeg','.png','.webp'}
def profile_id(name):return hashlib.sha256(name.encode('utf-8')).hexdigest()

def gallery_images(root,name):
    root=Path(root).resolve();folder=root/name
    if not folder.is_dir() or folder.resolve().parent!=root:return []
    return sorted(file for file in folder.iterdir() if file.is_file() and file.suffix.lower() in IMAGE_EXTENSIONS and file.resolve().parent==folder.resolve())

def date_window(args,records):
    try:
        start=date.fromisoformat(args['start']).isoformat() if args.get('start') else None
        end=date.fromisoformat(args['end']).isoformat() if args.get('end') else None
    except (TypeError,ValueError) as error:raise ValueError('Use valid start/end dates.') from error
    if start and end and start>end:raise ValueError('The end date must be on or after the start date.')
    return start,end


def student_summary(name,registered,records,campus_days,metadata=None):
    rows=sorted((row for row in records if row['name']==name),key=lambda row:(row['date'],row['time']),reverse=True)
    count=len({row['date'] for row in rows});photo_count=(metadata or {}).get('photo_count')
    if type(photo_count) is not int or photo_count<0:photo_count=None
    return {'id':profile_id(name),'name':name,'registered':name in registered,'photo_count':photo_count,
            'recorded_days':count,'campus_recorded_dates':campus_days,
            'coverage_pct':round(100*count/campus_days,2) if campus_days else None,
            'first_checkin':rows[-1] if rows else None,'last_checkin':rows[0] if rows else None}


def register_students(app,*,db_path=None,dataset_dir=None,provider=None,metadata_provider=None):
    gallery=Path(dataset_dir).resolve() if dataset_dir else None
    db=Path(db_path).resolve() if db_path else None
    blueprint=Blueprint('students',__name__)
    def load():
        if provider is not None:
            records,registered=provider();metadata=metadata_provider() if metadata_provider else {}
        else:
            records,_=read_records(db);registered=set(roster_names(gallery));metadata={name:{'photo_count':len(gallery_images(gallery,name))} for name in registered}
        registered=set(registered);names=registered|{row['name'] for row in records}
        return records,registered,names,metadata
    def lookup(identifier,records,registered,names,metadata):
        if not re.fullmatch(r'[a-f0-9]{64}',identifier):abort(404)
        name=next((name for name in names if profile_id(name)==identifier),None)
        if name is None:abort(404)
        return name
    @blueprint.route('/students')
    @role_required('management')
    def directory_page():return render_template('students.html',active_page='students')
    @blueprint.route('/students/lookup')
    @role_required('management')
    def lookup_page():
        records,registered,names,metadata=load();name=request.args.get('name','')
        if name not in names:abort(404)
        return redirect(url_for('students.detail_page',identifier=profile_id(name)))
    @blueprint.route('/students/<identifier>')
    @role_required('management')
    def detail_page(identifier):
        records,registered,names,metadata=load();lookup(identifier,records,registered,names,metadata)
        return render_template('student_detail.html',active_page='students',profile_identifier=identifier,local_gallery=gallery is not None)
    @blueprint.route('/api/students')
    @role_required('management')
    def directory():
        records,registered,names,metadata=load();days=len({row['date'] for row in records})
        rows=[student_summary(name,registered,records,days,metadata.get(name)) for name in sorted(names,key=str.casefold)]
        return jsonify(students=rows,registered_count=len(registered),historical_count=len(names-registered),total=len(rows),today=date.today().isoformat())
    @blueprint.route('/api/students/<identifier>')
    @role_required('management')
    def detail(identifier):
        records,registered,names,metadata=load();name=lookup(identifier,records,registered,names,metadata)
        try:start,end=date_window(request.args,records)
        except ValueError as error:return jsonify(error=str(error)),400
        selected=[row for row in records if (not start or row['date']>=start) and (not end or row['date']<=end)]
        days=len({row['date'] for row in selected});person=student_summary(name,registered,selected,days,metadata.get(name))
        all_person=student_summary(name,registered,records,len({row['date'] for row in records}),metadata.get(name))
        history=sorted((row for row in selected if row['name']==name),key=lambda row:(row['date'],row['time']),reverse=True)
        monthly={}
        for row in history:monthly[row['date'][:7]]=monthly.get(row['date'][:7],0)+1
        images=gallery_images(gallery,name) if gallery else []
        return jsonify(student=person,lifetime=all_person,history=history[:200],history_total=len(history),
                       monthly=[{'month':month,'recorded_days':count} for month,count in sorted(monthly.items())[-12:]],
                       photos=[{'index':index,'url':f'/api/students/{identifier}/photos/{index}'} for index in range(min(len(images),8))],
                       photo_access='local' if gallery is not None else 'station_only',
                       filters={'start':start,'end':end},
                       coverage_note='Coverage uses dates with any recorded campus attendance in this range, not scheduled classes or official exam eligibility.')
    @blueprint.route('/api/students/<identifier>/photos/<int:index>')
    @role_required('management')
    def photo(identifier,index):
        if gallery is None:abort(404)
        records,registered,names,metadata=load();name=lookup(identifier,records,registered,names,metadata)
        images=gallery_images(gallery,name)
        if index<0 or index>=min(len(images),8):abort(404)
        response=send_file(images[index],conditional=False,max_age=0)
        response.headers['Cache-Control']='private, no-store, max-age=0';response.headers['X-Content-Type-Options']='nosniff'
        return response
    @blueprint.route('/api/students/<identifier>/export')
    @role_required('management')
    def export(identifier):
        records,registered,names,metadata=load();name=lookup(identifier,records,registered,names,metadata)
        try:start,end=date_window(request.args,records)
        except ValueError as error:return jsonify(error=str(error)),400
        rows=[row for row in records if row['name']==name and (not start or row['date']>=start) and (not end or row['date']<=end)]
        buffer=io.StringIO(newline='');writer=csv.writer(buffer);writer.writerow(['Name','Date','Time'])
        safe_name="'"+name if name.lstrip().startswith(('=','+','-','@')) else name
        for row in sorted(rows,key=lambda row:(row['date'],row['time']),reverse=True):writer.writerow([safe_name,row['date'],row['time']])
        return send_file(io.BytesIO(buffer.getvalue().encode('utf-8-sig')),mimetype='text/csv',as_attachment=True,download_name='student_attendance.csv')
    app.register_blueprint(blueprint)
