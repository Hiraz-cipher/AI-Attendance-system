"""Firestore shared records with the station's unchanged durable SQLite outbox."""
import os
from pathlib import Path
import sqlite3
import threading
from storage import drain
from cloud_store import attendance_key,user_key

FIREBASE_ENABLED=False
_db=None
_worker=None
_stop=threading.Event()
_path=None
_error=None
_roster_signature=None


def init_firebase(db_path='attendance.db'):
    global FIREBASE_ENABLED,_db,_worker,_path,_error
    _path=db_path
    if not any(os.environ.get(key) for key in ('FIREBASE_CREDENTIALS_PATH','GOOGLE_APPLICATION_CREDENTIALS','FIREBASE_PROJECT_ID')):
        print('[firebase] Not configured. Local records remain queued for later sync.');return
    try:
        from cloud_store import get_store
        _db=get_store().client;FIREBASE_ENABLED=True;_error=None
    except Exception as error:
        _error=type(error).__name__;FIREBASE_ENABLED=False
        print(f'[firebase] Configuration failed ({_error}). Local queue retained.');return
    if _worker is None or not _worker.is_alive():
        _stop.clear();_worker=threading.Thread(target=_run,daemon=True);_worker.start()


def _send(name,day,clock):
    _db.collection('attendance').document(attendance_key(name,day)).set({'name':name,'date':day,'time':clock},timeout=10)


def _sync_roster():
    global _roster_signature
    root=Path(os.environ.get('ATTENDANCE_DATASET_DIR','dataset'))
    entries=tuple(sorted((p.name,sum(f.is_file() and f.suffix.lower() in ('.jpg','.jpeg','.png','.webp') for f in p.iterdir())) for p in root.iterdir() if p.is_dir())) if root.is_dir() else ()
    names=tuple(name for name,count in entries)
    counts=dict(entries)
    if not names or entries==_roster_signature:return
    station=os.environ.get('ATTENDANCE_STATION_ID','local-station')
    old={doc.to_dict().get('name') for doc in _db.collection('students').stream(timeout=30)
         if doc.to_dict().get('station_id')==station}
    for name in names:
        _db.collection('students').document(user_key(name)).set({'name':name,'active':True,'station_id':station,'photo_count':counts[name]},merge=True,timeout=10)
    for name in old-set(names):
        if isinstance(name,str):_db.collection('students').document(user_key(name)).set({'name':name,'active':False,'station_id':station},timeout=10)
    _roster_signature=entries


def _run():
    global _error
    while not _stop.is_set():
        try:
            drain(_path,_send)
            _sync_roster();_error=None
        except Exception as error:
            _error=type(error).__name__;print('[firebase] Retry deferred; local queue retained.')
        _stop.wait(10)


def status():
    with sqlite3.connect(_path or 'attendance.db') as connection:
        pending=connection.execute('SELECT COUNT(*) FROM sync_outbox').fetchone()[0]
        queued=connection.execute('SELECT last_error FROM sync_outbox WHERE last_error IS NOT NULL LIMIT 1').fetchone()
    return {'enabled':FIREBASE_ENABLED,'pending':pending,'last_error':queued[0] if queued else _error}


def stop_sync():_stop.set()
