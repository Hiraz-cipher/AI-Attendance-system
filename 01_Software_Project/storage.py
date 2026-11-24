"""SQLite migrations and atomic local attendance + durable cloud outbox."""
import os
import sqlite3
from datetime import datetime


def initialize(path):
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL)')
        duplicates = conn.execute('SELECT COUNT(*) FROM (SELECT 1 FROM attendance GROUP BY name,date HAVING COUNT(*)>1)').fetchone()[0]
        if duplicates:
            backup = str(path) + '.before_migration.bak'
            if not os.path.exists(backup):
                with sqlite3.connect(backup) as target:
                    conn.backup(target)
        conn.execute('BEGIN IMMEDIATE')
        # Preserve removed rows for audit; retain earliest time, then earliest ID.
        conn.execute('CREATE TABLE IF NOT EXISTS attendance_duplicate_archive AS SELECT * FROM attendance WHERE 0')
        condition = '''EXISTS (SELECT 1 FROM attendance b WHERE b.name=attendance.name AND b.date=attendance.date AND (b.time<attendance.time OR (b.time=attendance.time AND b.id<attendance.id)))'''
        conn.execute('INSERT INTO attendance_duplicate_archive SELECT * FROM attendance WHERE '+condition)
        conn.execute('DELETE FROM attendance WHERE '+condition)
        conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS attendance_person_day ON attendance(name,date)')
        conn.execute('''CREATE TABLE IF NOT EXISTS sync_outbox (name TEXT NOT NULL,date TEXT NOT NULL,time TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,last_error TEXT,PRIMARY KEY(name,date))''')
        conn.execute('''INSERT OR IGNORE INTO sync_outbox(name,date,time) SELECT name,date,time FROM attendance''') if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='sync_migrations'").fetchone() else None
        conn.execute('CREATE TABLE IF NOT EXISTS sync_migrations (version INTEGER PRIMARY KEY)')
        conn.execute('INSERT OR IGNORE INTO sync_migrations VALUES(1)')


def record(path, name, now=None):
    now = now or datetime.now()
    day, clock = now.strftime('%Y-%m-%d'), now.strftime('%H:%M:%S')
    with sqlite3.connect(path, timeout=15) as conn:
        cursor = conn.execute('INSERT OR IGNORE INTO attendance(name,date,time) VALUES(?,?,?)',(name,day,clock))
        if not cursor.rowcount:
            return False
        conn.execute('INSERT INTO sync_outbox(name,date,time) VALUES(?,?,?)',(name,day,clock))
    return True


def drain(path, send):
    """Idempotent remote writes; dequeue only after acknowledged success."""
    with sqlite3.connect(path, timeout=15) as conn:
        rows = conn.execute('SELECT name,date,time FROM sync_outbox LIMIT 100').fetchall()
    for name, day, clock in rows:
        try:
            send(name,day,clock)
        except Exception as error:
            with sqlite3.connect(path, timeout=15) as conn:
                conn.execute('UPDATE sync_outbox SET attempts=attempts+1,last_error=? WHERE name=? AND date=?',(type(error).__name__,name,day))
        else:
            with sqlite3.connect(path, timeout=15) as conn:
                conn.execute('DELETE FROM sync_outbox WHERE name=? AND date=?',(name,day))
