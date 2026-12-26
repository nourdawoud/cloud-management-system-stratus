"""QEMU VM lifecycle. Pure service layer: takes (con, cfg), returns dicts, raises CMSError."""
import json
import os
import shutil
import signal
import socket
import time
from pathlib import Path

import psutil
import yaml

from ..core import shell
from ..core import validators as v
from ..core.errors import CommandFailed, Conflict, NotFound, ValidationError

ALLOWED_KEYS = {"name", "vcpus", "memory_mb", "disk_gb", "iso"}
MAX_BATCH_VMS = 25


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _port_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _alive(pid, vm_name=None):
    if not pid:
        return False
    try:
        if hasattr(os, "WNOHANG"):  # POSIX only; Windows relies on psutil liveness below
            os.waitpid(pid, os.WNOHANG)  # reap if it is our zombie child
    except (ChildProcessError, OSError):
        pass
    try:
        p = psutil.Process(pid)
        if "qemu" not in p.name().lower() or p.status() == psutil.STATUS_ZOMBIE:
            return False
        if vm_name:
            cmd = p.cmdline()
            return "-name" in cmd and cmd.index("-name") + 1 < len(cmd) and cmd[cmd.index("-name") + 1] == vm_name
        return True
    except psutil.Error:
        return False


def normalize(spec, cfg):
    """Validate a raw spec (from form, CLI or YAML) into a clean dict."""
    if not isinstance(spec, dict):
        raise ValidationError("VM spec must be a mapping")
    extra = set(spec) - ALLOWED_KEYS
    if extra:
        raise ValidationError(f"Unknown field(s): {', '.join(sorted(extra))}",
                              hint=f"Allowed: {', '.join(sorted(ALLOWED_KEYS))}")
    iso = spec.get("iso") or None
    if iso and not Path(str(iso)).is_file():
        raise ValidationError(f"ISO file not found: {iso}")
    return {
        "name": v.vm_name(spec.get("name")),
        "vcpus": v.int_range(spec.get("vcpus", 1), "vcpus", 1, cfg.MAX_VCPUS),
        "memory_mb": v.int_range(spec.get("memory_mb", 1024), "memory_mb", 128, cfg.MAX_MEMORY_MB),
        "disk_gb": v.int_range(spec.get("disk_gb", 10), "disk_gb", 1, cfg.MAX_DISK_GB),
        "iso": str(Path(iso).resolve()) if iso else None,
    }


def parse_config(text):
    """YAML config file -> list of raw specs. Supports one VM or a `vms:` list."""
    if not isinstance(text, str) or len(text) > 16384:
        raise ValidationError("Config file must be text and no larger than 16 KB")
    try:
        stripped = text.lstrip()
        data = json.loads(text) if stripped.startswith(("{", "[")) else yaml.safe_load(text)
    except (yaml.YAMLError, json.JSONDecodeError) as e:
        raise ValidationError(f"Invalid YAML/JSON configuration: {e}")
    if isinstance(data, dict) and isinstance(data.get("vms"), list):
        return data["vms"]
    if isinstance(data, dict):
        return [data]
    raise ValidationError("Config must be a YAML mapping or contain a 'vms' list")


def _row(con, name):
    r = con.execute("SELECT * FROM vms WHERE name=?", (name,)).fetchone()
    if not r:
        raise NotFound(f"VM '{name}' not found")
    d = dict(r)
    real = "running" if _alive(d["pid"], name) else "stopped"
    if real != d["status"]:
        con.execute("UPDATE vms SET status=?, pid=? WHERE name=?",
                    (real, d["pid"] if real == "running" else None, name))
        con.commit()
        d["status"] = real
    return d


def get_vm(con, name):
    return _row(con, v.vm_name(name))


def list_vms(con):
    return [_row(con, r["name"]) for r in con.execute("SELECT name FROM vms ORDER BY name")]


def create_vm(con, cfg, spec, source="interactive"):
    s = normalize(spec, cfg)
    if con.execute("SELECT 1 FROM vms WHERE name=?", (s["name"],)).fetchone():
        raise Conflict(f"VM '{s['name']}' already exists")
    d = cfg.VM_DIR / s["name"]
    if d.exists():
        raise Conflict(f"VM directory already exists: {d}", hint="Remove the orphaned directory or choose another VM name")
    d.mkdir(parents=True, exist_ok=False)
    disk = d / "disk.qcow2"
    try:
        shell.run([cfg.QEMU_IMG, "create", "-f", "qcow2", str(disk), f"{s['disk_gb']}G"])
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    con.execute("INSERT INTO vms(name,vcpus,memory_mb,disk_gb,disk_path,iso_path,source) VALUES(?,?,?,?,?,?,?)",
                (s["name"], s["vcpus"], s["memory_mb"], s["disk_gb"], str(disk), s["iso"], source))
    con.commit()
    return _row(con, s["name"])


def create_vms_batch(con, cfg, specs, source="config"):
    """Validate the entire batch, provision disks, then commit all VM rows together."""
    if not isinstance(specs, list) or len(specs) > MAX_BATCH_VMS:
        raise ValidationError(f"Configuration must contain 1-{MAX_BATCH_VMS} VMs")
    normalized = [normalize(spec, cfg) for spec in specs]
    if not normalized:
        raise ValidationError("Configuration does not contain any VMs")
    names = [item["name"] for item in normalized]
    if len(names) != len(set(names)):
        raise Conflict("Configuration contains duplicate VM names")
    placeholders = ",".join("?" for _ in names)
    existing = {r[0] for r in con.execute(f"SELECT name FROM vms WHERE name IN ({placeholders})", names)}
    if existing:
        raise Conflict("VM already exists: " + ", ".join(sorted(existing)))
    paths = []
    try:
        for spec in normalized:
            directory = cfg.VM_DIR / spec["name"]
            if directory.exists():
                raise Conflict(f"VM directory already exists: {directory}")
            directory.mkdir(parents=True, exist_ok=False)
            paths.append(directory)
            disk = directory / "disk.qcow2"
            shell.run([cfg.QEMU_IMG, "create", "-f", "qcow2", str(disk), f"{spec['disk_gb']}G"])
        con.executemany(
            "INSERT INTO vms(name,vcpus,memory_mb,disk_gb,disk_path,iso_path,source) VALUES(?,?,?,?,?,?,?)",
            [(s["name"], s["vcpus"], s["memory_mb"], s["disk_gb"], str(cfg.VM_DIR / s["name"] / "disk.qcow2"), s["iso"], source) for s in normalized]
        )
        con.commit()
    except Exception:
        con.rollback()
        for directory in paths:
            shutil.rmtree(directory, ignore_errors=True)
        raise
    return [_row(con, name) for name in names]


def start_vm(con, cfg, name):
    vm = get_vm(con, name)
    if vm["status"] == "running":
        raise Conflict(f"VM '{name}' is already running")
    if not Path(vm["disk_path"]).is_file():
        raise NotFound("Disk image is missing", hint="Delete and recreate the VM")
    ssh = _free_port()
    vnc = next((5900 + n for n in range(1, 100) if _port_free(5900 + n)), None)
    if vnc is None:
        raise CommandFailed("No free VNC port in 5901-5999")
    accel = "kvm" if os.path.exists("/dev/kvm") else "tcg"
    args = [cfg.QEMU_BIN, "-name", name, "-m", str(vm["memory_mb"]), "-smp", str(vm["vcpus"]),
            "-accel", accel,
            "-drive", f"file={vm['disk_path']},format=qcow2,if=virtio",
            "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{ssh}-:22",
            "-device", "virtio-net-pci,netdev=n0",
            "-display", "none", "-vnc", f"127.0.0.1:{vnc - 5900}"]
    if vm["iso_path"]:
        args += ["-cdrom", vm["iso_path"], "-boot", "d"]
    log = Path(vm["disk_path"]).parent / "qemu.log"
    proc = shell.spawn(args, log_path=log)
    time.sleep(0.8)
    if proc.poll() is not None:
        tail = log.read_text(errors="replace").strip().splitlines()[-1:] or ["unknown error"]
        raise CommandFailed(f"QEMU exited immediately: {tail[0]}", hint=f"See {log}")
    con.execute("UPDATE vms SET status='running', pid=?, ssh_port=?, vnc_port=? WHERE name=?",
                (proc.pid, ssh, vnc, name))
    con.commit()
    return _row(con, name)


def stop_vm(con, name, timeout=8):
    vm = get_vm(con, name)
    if vm["status"] != "running":
        raise Conflict(f"VM '{name}' is not running")
    pid = vm["pid"]
    if not _alive(pid, name):
        con.execute("UPDATE vms SET status='stopped', pid=NULL WHERE name=?", (name,))
        con.commit()
        return _row(con, name)
    os.kill(pid, signal.SIGTERM)
    end = time.time() + timeout
    while time.time() < end and _alive(pid, name):
        time.sleep(0.2)
    if _alive(pid, name):
        if hasattr(signal, "SIGKILL"):
            os.kill(pid, signal.SIGKILL)
        else:  # Windows has no SIGKILL; psutil performs a hard terminate
            try:
                psutil.Process(pid).kill()
            except psutil.Error:
                pass
        time.sleep(0.3)
    con.execute("UPDATE vms SET status='stopped', pid=NULL WHERE name=?", (name,))
    con.commit()
    return _row(con, name)


def _stopped_disk(con, name):
    vm = get_vm(con, name)
    if vm["status"] == "running":
        raise Conflict("Stop the VM first (disk images cannot be modified while in use)")
    return vm


def delete_vm(con, cfg, name):
    vm = _stopped_disk(con, name)
    shutil.rmtree(Path(vm["disk_path"]).parent, ignore_errors=True)
    con.execute("DELETE FROM vms WHERE name=?", (name,))
    con.commit()


def list_snapshots(con, cfg, name):
    vm = get_vm(con, name)
    out = shell.run([cfg.QEMU_IMG, "snapshot", "-l", vm["disk_path"]]).stdout.splitlines()
    snaps = []
    for line in out:
        p = line.split()
        if len(p) >= 5 and p[0].isdigit():
            snaps.append({"id": p[0], "tag": p[1], "size": p[2] + (p[3] if p[3] in "KMGT" or p[3].endswith("iB") else ""),
                          "date": " ".join(p[-4:-2]) if len(p) >= 6 else ""})
    return snaps


def snapshot(con, cfg, name, action, tag):
    tag = v.vm_name(tag)
    vm = _stopped_disk(con, name)
    flag = {"create": "-c", "restore": "-a", "delete": "-d"}[action]
    shell.run([cfg.QEMU_IMG, "snapshot", flag, tag, vm["disk_path"]])
    return list_snapshots(con, cfg, name)


def clone_vm(con, cfg, src, new_name):
    """Template-style clone: new qcow2 backed by the source disk (fast, space-efficient)."""
    base = _stopped_disk(con, src)
    new_name = v.vm_name(new_name)
    if con.execute("SELECT 1 FROM vms WHERE name=?", (new_name,)).fetchone():
        raise Conflict(f"VM '{new_name}' already exists")
    d = cfg.VM_DIR / new_name
    if d.exists():
        raise Conflict(f"VM directory already exists: {d}")
    d.mkdir(parents=True, exist_ok=False)
    disk = d / "disk.qcow2"
    try:
        shell.run([cfg.QEMU_IMG, "create", "-f", "qcow2", "-b", base["disk_path"], "-F", "qcow2",
                   str(disk), f"{base['disk_gb']}G"])
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    con.execute("INSERT INTO vms(name,vcpus,memory_mb,disk_gb,disk_path,iso_path,source) VALUES(?,?,?,?,?,?,?)",
                (new_name, base["vcpus"], base["memory_mb"], base["disk_gb"], str(disk), None, f"clone:{src}"))
    con.commit()
    return _row(con, new_name)
