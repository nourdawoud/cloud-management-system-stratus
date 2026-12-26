"""Telemetry sampler, alert rules, anomaly detection and capacity insights.

Pure helpers (zscore_anomaly, linear_slope) are separated from I/O so they are unit-testable.
"""
import statistics
import threading
import time

import psutil

from .. import db
from ..core import shell


def zscore_anomaly(values, z_min=3.0, min_delta=15.0, min_n=20):
    """Latest value vs the preceding window. Returns (is_anomaly, z). min_delta stops
    near-zero variance series from flagging tiny wiggles."""
    if len(values) < min_n:
        return False, 0.0
    hist, last = values[:-1], values[-1]
    mean = statistics.fmean(hist)
    sd = statistics.pstdev(hist) or 1e-9
    z = (last - mean) / sd
    return (z >= z_min and last - mean >= min_delta), round(z, 1)


def linear_slope(points):
    """Least-squares slope (units/sec) of [(t, y)...]."""
    n = len(points)
    if n < 5:
        return 0.0
    mt = sum(t for t, _ in points) / n
    my = sum(y for _, y in points) / n
    den = sum((t - mt) ** 2 for t, _ in points)
    return sum((t - mt) * (y - my) for t, y in points) / den if den else 0.0


def _pct(s):
    try:
        return float(str(s).strip().rstrip("%"))
    except ValueError:
        return 0.0


class Monitor:
    def __init__(self, cfg, con=None):
        self.cfg = cfg
        self.con = con or db.connect(cfg.DB_PATH)
        self.latest = {"host": {}, "vms": {}, "containers": {}}
        self.docker_ok = None
        self._procs, self._streak, self._last_alert = {}, {}, {}
        self._n = 0
        self._stop = threading.Event()
        self._thread = None

    # ---------- lifecycle ----------
    def start(self):
        psutil.cpu_percent(None)  # prime
        self._thread = threading.Thread(target=self._loop, name="cms-sampler", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception as e:  # sampler must never die
                self.latest["error"] = str(e)
            self._stop.wait(self.cfg.METRIC_INTERVAL_S)

    # ---------- collectors (monkeypatched in tests) ----------
    def collect_host(self):
        vm = psutil.virtual_memory()
        try:
            disk = psutil.disk_usage(str(self.cfg.VM_DIR)).percent
        except OSError:
            disk = 0.0
        return {"cpu": psutil.cpu_percent(None), "mem": vm.percent, "disk": disk,
                "mem_used_mb": round(vm.used / 2**20), "mem_total_mb": round(vm.total / 2**20),
                "cpu_count": psutil.cpu_count(logical=True) or 1}

    def collect_vms(self):
        out, crashed = {}, []
        for r in self.con.execute("SELECT name,pid,vcpus,memory_mb FROM vms WHERE status='running'"):
            try:
                p = self._procs.get(r["pid"]) or psutil.Process(r["pid"])
                if self._procs.get(r["pid"]) is None:
                    p.cpu_percent(None)
                    self._procs[r["pid"]] = p
                if p.status() == psutil.STATUS_ZOMBIE or "qemu" not in p.name().lower():
                    raise psutil.NoSuchProcess(r["pid"])
                out[r["name"]] = {"cpu": min(100.0, p.cpu_percent(None) / max(r["vcpus"], 1)),
                                  "mem": min(100.0, p.memory_info().rss / (r["memory_mb"] * 2**20) * 100)}
            except psutil.Error:
                self._procs.pop(r["pid"], None)
                crashed.append(r["name"])
        return out, crashed

    def collect_containers(self):
        if not shell.which("docker"):
            self.docker_ok = False
            return {}
        try:
            rows = shell.run(["docker", "stats", "--no-stream", "--format", "{{json .}}"], timeout=15).stdout
        except Exception:
            self.docker_ok = False
            self.latest["containers"] = {}
            return {}
        import json
        self.docker_ok = True
        return {c["Name"]: {"cpu": _pct(c["CPUPerc"]), "mem": _pct(c["MemPerc"]), "usage": c["MemUsage"]}
                for c in map(json.loads, filter(str.strip, rows.splitlines()))}

    # ---------- main tick ----------
    def tick(self, now=None):
        now = now or time.time()
        self._n += 1
        host = self.collect_host()
        vms, crashed = self.collect_vms()
        conts = self.collect_containers() if self._n % self.cfg.CONTAINER_EVERY_N == 0 else None
        rows = [(now, "host", "host", host["cpu"], host["mem"], str(host["disk"]))]
        rows += [(now, "vm", k, s["cpu"], s["mem"], "") for k, s in vms.items()]
        if conts is not None:
            rows += [(now, "container", k, s["cpu"], s["mem"], s.get("usage", "")) for k, s in conts.items()]
            self.latest["containers"] = conts
        self.con.executemany("INSERT INTO metrics(ts,scope,ref,cpu,mem,extra) VALUES(?,?,?,?,?,?)", rows)
        self.latest.update(ts=now, host=host, vms=vms)
        for name in crashed:
            self.con.execute("UPDATE vms SET status='stopped', pid=NULL WHERE name=?", (name,))
            self._raise("critical", "vm", name, "VM process exited unexpectedly", now)
        self._rules("host", "host", host["cpu"], host["mem"], now, disk=host["disk"])
        for k, s in vms.items():
            self._rules("vm", k, s["cpu"], s["mem"], now)
        for k, s in (conts or {}).items():
            self._rules("container", k, s["cpu"], s["mem"], now)
        if self._n % 100 == 0:
            self.con.execute("DELETE FROM metrics WHERE ts<?", (now - self.cfg.METRIC_RETENTION_S,))
        self.con.commit()

    # ---------- alert rules ----------
    def _raise(self, sev, scope, ref, msg, now):
        key = (scope, ref, msg)
        if now - self._last_alert.get(key, 0) < self.cfg.ALERT_COOLDOWN_S:
            return
        self._last_alert[key] = now
        self.con.execute("INSERT INTO alerts(ts,severity,scope,ref,message) VALUES(?,?,?,?,?)",
                         (now, sev, scope, ref, msg))

    def _streak_hit(self, key, cond):
        self._streak[key] = self._streak.get(key, 0) + 1 if cond else 0
        return self._streak[key] == self.cfg.ALERT_STREAK

    def _rules(self, scope, ref, cpu, mem, now, disk=None):
        c = self.cfg
        if self._streak_hit((scope, ref, "cpu"), cpu >= c.CPU_ALERT_PCT):
            self._raise("warning", scope, ref, f"CPU above {c.CPU_ALERT_PCT}% for {c.ALERT_STREAK} samples (now {cpu:.0f}%)", now)
        if self._streak_hit((scope, ref, "mem"), mem >= c.MEM_ALERT_PCT):
            self._raise("critical", scope, ref, f"Memory above {c.MEM_ALERT_PCT}% (now {mem:.0f}%)", now)
        if disk is not None and disk >= c.DISK_ALERT_PCT:
            self._raise("critical", scope, ref, f"Disk above {c.DISK_ALERT_PCT}% (now {disk:.0f}%)", now)
        for metric, vals in (("CPU", self._recent(scope, ref, "cpu")), ("memory", self._recent(scope, ref, "mem"))):
            hit, z = zscore_anomaly(vals)
            if hit:
                self._raise("info", scope, ref, f"Anomaly: {metric} spike {vals[-1]:.0f}% (z={z})", now)

    def _recent(self, scope, ref, col, n=31):
        r = self.con.execute(f"SELECT {col} FROM metrics WHERE scope=? AND ref=? ORDER BY ts DESC LIMIT ?",
                             (scope, ref, n)).fetchall()
        return [x[0] for x in reversed(r)]

    # ---------- queries for the API ----------
    def history(self, scope, ref, window_s=300):
        r = self.con.execute("SELECT ts,cpu,mem FROM metrics WHERE scope=? AND ref=? AND ts>=? ORDER BY ts",
                             (scope, ref, time.time() - window_s)).fetchall()
        return [{"ts": x["ts"], "cpu": round(x["cpu"], 1), "mem": round(x["mem"], 1)} for x in r]

    def insights(self, now=None):
        now = now or time.time()
        out = []
        pts = [(x["ts"], x["mem"]) for x in self.con.execute(
            "SELECT ts,mem FROM metrics WHERE scope='host' AND ts>=? ORDER BY ts", (now - 600,))]
        slope = linear_slope(pts)
        if len(pts) >= 5 and slope > 0.001 and pts[-1][1] < 100:
            eta_min = (100 - pts[-1][1]) / slope / 60
            if 0 < eta_min < 120:
                out.append({"kind": "forecast", "severity": "warning", "ref": "host",
                            "message": f"Host memory is rising {slope * 60:.2f} percentage points/min; projected full in about {eta_min:.0f} min",
                            "basis": f"Least-squares trend over {len(pts)} samples in the last 10 minutes"})
        for scope in ("vm", "container"):
            for r in self.con.execute("SELECT ref, AVG(cpu) a, AVG(mem) m, COUNT(*) n FROM metrics "
                                      "WHERE scope=? AND ts>=? GROUP BY ref", (scope, now - 300)):
                if r["n"] >= 30 and r["a"] < 8:
                    out.append({"kind": "rightsize", "severity": "info", "ref": r["ref"],
                                "message": f"{scope} '{r['ref']}' averaged {r['a']:.0f}% CPU over 5 min; resources may be oversized",
                                "basis": f"{r['n']} samples; mean CPU below 8%"})
                if r["n"] >= 10 and r["a"] > 80:
                    out.append({"kind": "hot", "severity": "warning", "ref": r["ref"],
                                "message": f"{scope} '{r['ref']}' averaged {r['a']:.0f}% CPU; consider raising its limit",
                                "basis": f"{r['n']} samples; mean CPU above 80%"})
        for a in self.con.execute("SELECT scope,ref,message FROM alerts WHERE message LIKE 'Anomaly:%' AND ts>=?", (now - 600,)):
            out.append({"kind": "anomaly", "severity": "info", "ref": a["ref"], "message": a["message"]})
        return out

    def snapshot(self):
        n = self.con.execute("SELECT COUNT(*) FROM alerts WHERE acknowledged=0").fetchone()[0]
        return {**self.latest, "alerts_unack": n, "docker_ok": self.docker_ok}
