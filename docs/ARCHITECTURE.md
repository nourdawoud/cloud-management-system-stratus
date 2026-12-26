# System Architecture

## Design goals

1. Satisfy the official QEMU and Docker workflows directly.
2. Keep infrastructure operations behind a small service layer.
3. Avoid shell injection: subprocess arguments are arrays and `shell=True` is never used.
4. Validate names, paths, tags, resource limits, and uploaded configuration before invoking system tools.
5. Separate observed telemetry from recommendations; insights expose the rule/basis used.
6. Keep the UI dependency-light so the application can run without a frontend build chain.

## Component map

```text
┌────────────────────────────────────────────────────────────────────┐
│ Browser: HTML + CSS + Vanilla JS                                    │
│ Overview | VMs | Containers | Image Registry | Metrics | Alerts     │
└───────────────────────────────┬────────────────────────────────────┘
                                │ JSON / multipart / SSE
┌───────────────────────────────▼────────────────────────────────────┐
│ Flask application + API blueprints                                  │
│ /api/vms | /api/images | /api/containers | /api/metrics | /alerts   │
└───────────────┬──────────────────────────────────────┬─────────────┘
                │                                      │
┌───────────────▼────────────┐          ┌──────────────▼─────────────┐
│ Domain services            │          │ Monitor                    │
│ qemu.py / dockerx.py       │          │ psutil + docker stats      │
└───────────────┬────────────┘          │ thresholds / z-score       │
                │                       │ trend / right-sizing rules  │
┌───────────────▼────────────┐          └──────────────┬─────────────┘
│ core.shell + validators    │                         │
│ subprocess gateway         │                         │
└──────────┬─────────┬───────┘                         │
           │         │                                 │
      QEMU / qemu-img  Docker CLI                       │
           │         │                                 │
           └─────────┴───────────────┬─────────────────┘
                                     │
                         ┌───────────▼──────────┐
                         │ SQLite               │
                         │ VMs / metrics /      │
                         │ alerts / audit events│
                         └──────────────────────┘
```

## Modules

- `cms/api/`: HTTP contracts and request parsing; no direct shell commands.
- `cms/services/qemu.py`: VM spec normalization, QCOW2 provisioning, process lifecycle, snapshots, and backing-file clones.
- `cms/services/dockerx.py`: Dockerfile creation, image build/list/search/pull, container list/stop/run/logs/stats.
- `cms/services/monitor.py`: host and workload sampling, metric persistence, threshold/streak alerts, z-score spike detection, least-squares memory trend, and CPU right-sizing hints.
- `cms/core/validators.py`: server-side validation and safe path confinement.
- `cms/core/shell.py`: single subprocess gateway; commands are passed as argument arrays with timeouts.
- `cms/db.py`: SQLite schema and audit helper.
- `cms/templates/` and `cms/static/`: responsive product interface.

## Data model

| Table | Purpose | Key fields |
|---|---|---|
| `vms` | VM inventory and process state | name, vCPU, memory, disk path, ISO, PID, status |
| `metrics` | Time-series samples | timestamp, scope, reference, CPU, memory, extra |
| `alerts` | Alert lifecycle | timestamp, severity, scope, reference, message, acknowledged |
| `events` | Audit trail | timestamp, action, target, detail, success flag |

SQLite is appropriate for a single-host course demo. A production multi-user control plane should use PostgreSQL, migrations, per-request database sessions, authorization, and an operational backup strategy.

## API contract

Success: `{"ok": true, "data": ...}`

Failure: `{"ok": false, "error": {"code": ..., "message": ..., "hint": ...}}`

The API validates all external input before reaching the service layer. `core.shell` does not use a shell interpreter.

## VM provisioning flow

1. Accept interactive JSON or YAML/JSON configuration.
2. Normalize and validate name, vCPU, memory, disk, and optional ISO.
3. Create a per-VM directory and QCOW2 disk using `qemu-img`.
4. Persist metadata in SQLite.
5. Start QEMU as a detached process with KVM when `/dev/kvm` is available, otherwise TCG.
6. Record the PID and local SSH-forward/VNC ports. Stop verifies the QEMU process identity before signaling it.

Config batches are validated first. Disk creation occurs before a single database commit; if provisioning fails, created directories are removed and no VM rows are committed.

## Monitoring and analytics

- Host CPU, memory, and disk usage are collected using `psutil`.
- VM CPU and memory are collected from QEMU processes.
- Docker workload CPU/memory are collected with `docker stats --no-stream`.
- Threshold alerts require a configured streak for CPU and memory; alert cooldown suppresses duplicate events.
- Spike detection compares the latest sample to a historical window using a z-score and minimum absolute delta.
- Memory forecast uses least-squares slope over recent host samples. It is a short-horizon heuristic, not an ML model or an SLA guarantee.
- Right-sizing signals use observed average CPU and minimum sample counts. They are advisory and must be reviewed before changing resource allocations.

## Security and operating boundary

The server binds to loopback by default. Docker daemon access is highly privileged on many systems; users who can control the Docker socket may effectively control the host. Do not expose the application to a public network. Production use requires authentication, authorization, CSRF defenses, TLS, secrets management, stronger process supervision, and an explicit threat model.
