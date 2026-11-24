import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from storage import initialize, record, drain
from verification import VerificationGuard

class StepOneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name)/'attendance.db')
    def tearDown(self): self.tmp.cleanup()
    def test_legacy_migration_preserves_backup_and_earliest(self):
        with sqlite3.connect(self.path) as c:
            c.execute('CREATE TABLE attendance(id INTEGER PRIMARY KEY,name TEXT,date TEXT,time TEXT)')
            c.executemany('INSERT INTO attendance VALUES(?,?,?,?)',[(1,'A','2026-11-07','12:00:00'),(2,'A','2026-11-07','09:00:00'),(3,'A','2026-11-07','09:00:00')])
        initialize(self.path)
        initialize(self.path)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT time FROM attendance').fetchall(), [('09:00:00',)])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM attendance_duplicate_archive').fetchone()[0],2)
            with self.assertRaises(sqlite3.IntegrityError): c.execute("INSERT INTO attendance(name,date,time) VALUES('A','2026-11-07','15:00:00')")
        with sqlite3.connect(self.path+'.before_migration.bak') as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM attendance').fetchone()[0],3)
    def test_daily_uniqueness_and_restart(self):
        initialize(self.path)
        self.assertTrue(record(self.path,'A',datetime(2026,11,7,9)))
        initialize(self.path)
        self.assertFalse(record(self.path,'A',datetime(2026,11,7,10)))
        self.assertTrue(record(self.path,'A',datetime(2026,11,8,9)))
    def test_failed_sync_survives_restart_then_recovers(self):
        initialize(self.path)
        record(self.path,'A')
        def offline(*args): raise ConnectionError('offline')
        drain(self.path,offline)
        initialize(self.path)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT attempts FROM sync_outbox').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM attendance').fetchone()[0],1)
        sent=[]
        drain(self.path,lambda *row:sent.append(row))
        drain(self.path,lambda *row:sent.append(row))
        self.assertEqual(len(sent),1)
        with sqlite3.connect(self.path) as c: self.assertEqual(c.execute('SELECT COUNT(*) FROM sync_outbox').fetchone()[0],0)
    def test_identity_change_and_absence_require_new_evidence(self):
        class Detector:
            def __init__(self): self.resets=0
            def reset(self): self.resets+=1
        detector=Detector(); guard=VerificationGuard()
        live={'face_found':True,'is_live':True}
        self.assertFalse(guard.check('A',live,detector))
        self.assertTrue(guard.check('A',live,detector))
        self.assertFalse(guard.check('B',live,detector))
        self.assertFalse(guard.check('B',{'face_found':True,'is_live':False},detector))
        self.assertTrue(guard.check('B',live,detector))
        self.assertFalse(guard.check('B',{'face_found':False,'is_live':True},detector))
        guard.clear(detector)
        self.assertFalse(guard.check('B',live,detector))
        self.assertFalse(guard.check(None,live,detector))

if __name__=='__main__': unittest.main()
