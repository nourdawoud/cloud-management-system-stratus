"""SQLite persistence: VM registry, metric history, alerts, audit events."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS vms(
  name TEXT PRIMARY KEY, vcpus INT, memory_mb INT, disk_gb INT, disk_path TEXT,
  iso_path TEXT, status TEXT DEFAULT 'stopped', pid INT, vnc_port INT, ssh_port INT,
  source TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS metrics(
  ts REAL, scope TEXT, ref TEXT, cpu REAL, mem REAL, extra TEXT);
CREATE INDEX IF NOT EXISTS ix_metrics ON metrics(scope, ref, ts);
CREATE TABLE IF NOT EXISTS alerts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, severity TEXT, scope TEXT, ref TEXT,
  message TEXT, acknowledged INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL DEFAULT (strftime('%s','now')),
  action TEXT, target TEXT, detail TEXT, ok INT);
"""


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def audit(con, action, target, detail="", ok=True):
    con.execute("INSERT INTO events(action,target,detail,ok) VALUES(?,?,?,?)",
                (action, target, detail, int(ok)))
    con.commit()
