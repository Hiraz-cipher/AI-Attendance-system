"""Firestore-only online data access. Does not import camera or ML libraries."""
import hashlib
import os
import re
import time
from datetime import date


def user_key(username): return hashlib.sha256(username.encode('utf-8')).hexdigest()

def attendance_key(name, day):
    key=f'{name}_{day}'
    return key if '/' not in key and len(key.encode('utf-8'))<1400 else user_key(key)


def normalise_records(documents):
    records={}
    for item in documents:
        row=item.to_dict() if hasattr(item,'to_dict') else item
        if not isinstance(row,dict):continue
        name,day,clock=row.get('name'),row.get('date'),row.get('time')
        try:
            if not isinstance(name,str) or not name.strip():continue
            day=date.fromisoformat(day).isoformat()
            if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d',clock):continue
        except (ValueError,TypeError):continue
        key=(name,day)
        if key not in records or clock<records[key]['time']:records[key]={'name':name,'date':day,'time':clock}
    return sorted(records.values(),key=lambda row:(row['date'],row['time'],row['name']))


class FirestoreStore:
    def __init__(self,client):self.client=client
    def snapshot(self):
        records=normalise_records(self.client.collection('attendance').stream(timeout=30))
        names={doc.to_dict()['name'] for doc in self.client.collection('students').stream(timeout=30)
               if doc.to_dict().get('active') is True and isinstance(doc.to_dict().get('name'),str)}
        return records,names
    def student_metadata(self):
        return {doc.to_dict()["name"]: {"photo_count":doc.to_dict().get("photo_count")}
                for doc in self.client.collection("students").stream(timeout=30)
                if isinstance(doc.to_dict().get("name"),str)}
    def get_user(self,username):
        doc=self.client.collection('portal_users').document(user_key(username)).get(timeout=10)
        data=doc.to_dict() if doc.exists else None
        return data if data and data.get('username')==username else None
    def reserve_login(self,username,address):
        from firebase_admin import firestore
        ref=self.client.collection('portal_login_attempts').document(user_key(username+'|'+address))
        now=time.time()
        @firestore.transactional
        def reserve(transaction):
            snap=ref.get(transaction=transaction)
            data=snap.to_dict() if snap.exists else {}
            reset=now-float(data.get('start',0))>=900
            count=0 if reset else int(data.get('count',0))
            if count>=10:return False
            transaction.set(ref,{'start':now if reset else data.get('start',now),'count':count+1})
            return True
        return reserve(self.client.transaction())


_store=None

def get_store():
    global _store
    if _store is not None:return _store
    import firebase_admin
    from firebase_admin import credentials,firestore
    expected=os.environ.get('FIREBASE_PROJECT_ID')
    path=os.environ.get('FIREBASE_CREDENTIALS_PATH')
    credential=credentials.Certificate(path) if path else credentials.ApplicationDefault()
    if path and expected and credential.project_id!=expected:raise ValueError('Credential and FIREBASE_PROJECT_ID do not match.')
    options={'projectId':expected} if expected else None
    try:application=firebase_admin.get_app('attend-shared')
    except ValueError:application=firebase_admin.initialize_app(credential,options,name='attend-shared')
    if expected and application.project_id!=expected:raise ValueError('Firebase project does not match configuration.')
    _store=FirestoreStore(firestore.client(app=application))
    return _store
