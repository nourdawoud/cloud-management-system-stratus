# Stratus Cloud Management System — Official Documentation

**Version:** 1.0.0  
**Generated:** December 26, 2026  
**Stack:** Python 3.12 · Flask 3 · SQLite (WAL) · psutil · PyYAML · QEMU (`qemu-img` / `qemu-system-x86_64`) · Docker Engine · Vanilla HTML/CSS/JS

> **Naming Note:** The web UI and package archive use the **Stratus** brand (`Stratus — Cloud Management System`, `v1.0.0`). Earlier documentation files in the repository (`README.md`, `USER_MANUAL.md`, `PROJECT_AND_TESTING_REPORT.md`) and `examples/Dockerfile` still reference the previous name **Northstar**; both refer to the same codebase and API.

> **Security Boundary:** Stratus is a single-host local control plane intended for laboratory and demonstration use. The default server binds to `127.0.0.1:5000` and does not include authentication, RBAC, CSRF protection, or TLS. Do not expose it to an untrusted network.

---

## Table of Contents

1. [Overview & Requirements Coverage](#1-overview--requirements-coverage)
2. [System Architecture & Data Model](#2-system-architecture--data-model)
3. [Installation & Configuration](#3-installation--configuration)
4. [Web Interface Walkthrough](#4-web-interface-walkthrough)
5. [Interactive Terminal CLI](#5-interactive-terminal-cli)
6. [REST API Reference](#6-rest-api-reference)
7. [Security Controls & Input Validation](#7-security-controls--input-validation)
8. [Automated Testing & Verification Results](#8-automated-testing--verification-results)
9. [Live Demo Runbook](#9-live-demo-runbook)
10. [Troubleshooting & Known Limitations](#10-troubleshooting--known-limitations)

---

## 1. Overview & Requirements Coverage

**Stratus** is a local cloud control plane for managing **QEMU virtual machines** and **Docker workloads**, augmented with background host/workload telemetry, threshold and anomaly alerting, explainable capacity recommendations, and a persistent audit log.

| Requirement | Implementation in Stratus | Verification |
|---|---|---|
| Create a VM from interactive input | **Virtual machines → Create VM** modal, `POST /api/vms`, CLI option `1` | Unit/API test + live `qemu-img` QCOW2 creation (`app-node-01`) |
| Create VM(s) from a configuration file | **Upload config** (YAML/JSON), `POST /api/vms/from-config`, CLI option `2`; atomic batch rollback | Unit/API test + live `examples/vms.yaml` (`demo-web-01`, `demo-cache-01`) |
| Create a Dockerfile at a requested path | **Image registry → New Dockerfile** modal, `POST /api/images/dockerfile`, CLI option `6`; path confined to `CMS_DOCKERFILE_ROOT` | Path-traversal test + live `web/Dockerfile` creation |
| Build an image from Dockerfile & tag | **Image registry → Build an image**, `POST /api/images/build`, CLI option `7` | Mocked command test + live `stratus/demo:1.0` build |
| List all local Docker images | **Image registry → Local images**, `GET /api/images`, CLI option `8` | Live Docker daemon listing |
| List running containers | **Containers** table, `GET /api/containers`, CLI option `9` | Live Docker daemon listing |
| Stop a selected container | **Containers → Stop**, `POST /api/containers/<ref>/stop`, CLI option `10` | Command assertion + live API stop |
| Search local images by name/tag | **Local images** search bar, `GET /api/images/search?q=`, CLI option `11` | Filtered repository/tag test |
| Search Docker Hub | **Explore Docker Hub**, `GET /api/images/hub-search?q=`, CLI option `12` | Live Docker Hub search |
| Pull an image from Docker Hub | Search result **Pull** button, `POST /api/images/pull`, CLI option `13` | Live image pulls |
| Observability & Governance *(Differentiators)* | Background sampler (`psutil` + `docker stats`), streak/cooldown alerts, z-score anomaly detector, least-squares memory trend, right-sizing hints, audit log | Automated tests and documented live telemetry evidence |

## 2. System Architecture & Data Model

### 2.1 Layered Component Flow

```text
Browser (HTML / CSS / Vanilla JS — no build chain)
        │  JSON / multipart / SSE (/api/stream)
Flask App + Domain API Blueprints (cms/api/)
   ├── /api/vms           ──► cms/services/qemu.py     ──┐
   ├── /api/images        ──► cms/services/dockerx.py  ──┼─► cms/core/shell.py (arg arrays, no shell=True)
   ├── /api/containers    ──► cms/services/dockerx.py  ──┘      ├── qemu-img / qemu-system-x86_64
   └── /api/metrics, etc. ──► cms/services/monitor.py           └── docker CLI
                                  │ (psutil + docker stats)
                          SQLite (WAL mode) — data/cms.db
                             Tables: vms, metrics, alerts, events
```

### 2.2 Repository Layout

| Path | Responsibility |
|---|---|
| `run.py` | Entry point starting Flask on `127.0.0.1:5000` (`threaded=True`, `debug=False`) |
| `cli.py` | 13-option interactive terminal front-end mirroring mandatory workflows |
| `cms/config.py` | Centralized configuration from `CMS_*` environment variables |
| `cms/db.py` | SQLite WAL connection helper, schema DDL, and audit helper |
| `cms/core/errors.py` | Typed errors mapped to consistent HTTP status codes and JSON payloads |
| `cms/core/validators.py` | Strict input validation for VM names, image refs, paths, CPU, memory and ports |
| `cms/core/shell.py` | Central subprocess gateway enforcing argument arrays and timeouts |
| `cms/services/qemu.py` | VM provisioning, YAML/JSON batch parsing, QCOW2 disks, snapshots, cloning and process checks |
| `cms/services/dockerx.py` | Dockerfile creation, build/list/search/pull, container run/list/stop/logs/stats |
| `cms/services/monitor.py` | Background sampler, alerts, z-score anomaly detection, memory trend and insights |
| `cms/api/*.py` | HTTP blueprints for VMs, images, containers and monitoring |
| `cms/templates/index.html`, `cms/static/` | Responsive dashboard, CSS design system and vanilla JS controller |
| `examples/` | Sample VM YAML manifest and Dockerfile |
| `tests/` | Automated pytest suite |

### 2.3 SQLite Database Schema

| Table | Purpose |
|---|---|
| `vms` | Persistent VM inventory and runtime process/port tracking |
| `metrics` | Time-series telemetry for host, VMs and containers |
| `alerts` | Threshold breaches, crashes and statistical anomalies |
| `events` | Chronological audit trail of operations and API errors |

## 3. Installation & Configuration

### 3.1 Prerequisites

- Python 3.10+ (documented verification on Python 3.12.16)
- Docker Engine or Docker Desktop with daemon reachable by the current user
- `qemu-img` (`qemu-utils`) and `qemu-system-x86_64` (`qemu-system-x86`)
- Linux `/dev/kvm` for hardware acceleration; QEMU can fall back to slower TCG emulation

### 3.2 Ubuntu / Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip qemu-system-x86 qemu-utils docker.io
sudo usermod -aG docker "$USER"   # log out/in after adding group membership

cd cms
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000`. Stop with `Ctrl+C`.

### 3.3 Windows PowerShell

```powershell
cd cms
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py run.py
```

Docker Desktop must be running. For QEMU/KVM VM boot operations, use Ubuntu/Linux or WSL2 with supported virtualization access.

### 3.4 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `CMS_DB` | `./data/cms.db` | SQLite database path |
| `CMS_VM_DIR` | `./vms` | VM directories, QCOW2 disks and logs |
| `CMS_DOCKERFILE_ROOT` | `./dockerfiles` | Sandboxed Dockerfile root |
| `CMS_QEMU` | `qemu-system-x86_64` | QEMU emulator binary |
| `CMS_QEMU_IMG` | `qemu-img` | QEMU disk utility |
| `CMS_METRIC_INTERVAL` | `2` | Background sampling interval in seconds |
| `CMS_METRIC_RETENTION` | `3600` | Metric retention horizon in seconds |
| `CMS_CMD_TIMEOUT` | `30` | Default subprocess timeout |
| `CMS_SAMPLER` | `1` | Set to `0` to disable background sampling |

Built-in limits: maximum 16 vCPUs, 32768 MB memory and 500 GB disk. Default CPU alert threshold is 85%; memory/disk thresholds are 90%, with a three-sample streak and 120-second cooldown.

## 4. Web Interface Walkthrough

- **Infrastructure Overview:** host CPU and memory KPIs, VM/container counts, utilization chart, service readiness, latest alerts, recommendations and bounded load-demo controls.
- **Virtual Machines:** inventory, interactive provisioning, YAML/JSON batch provisioning, lifecycle controls, snapshots and cloning. Snapshot and clone operations require the VM to be stopped.
- **Image Registry:** local image inventory and filtering, Docker Hub search and pull, Dockerfile creation and image build.
- **Containers:** running workload inventory, IDs, image, status, port bindings, logs, stop action, and run form with optional CPU/memory limits and port mappings.
- **Metrics & Insights:** historical CPU/memory/disk windows, operational insights and explainable evidence.
- **Alerts:** threshold, crash and anomaly alerts; filter unacknowledged items and acknowledge one or all.
- **Activity Log:** chronological control-plane actions and handled API failures stored in SQLite.

## 5. Interactive Terminal CLI

Run `python cli.py` from the `cms/` directory. The 13-option interactive menu calls the same service layer and SQLite database as the web interface. It covers VM create/config/list/start/stop, Dockerfile create, image build/list/search, Docker Hub search/pull, and container list/stop.

## 6. REST API Reference

All endpoints return a consistent JSON envelope:

- Success: `{"ok": true, "data": ...}`
- Error: `{"ok": false, "error": {"code": "...", "message": "...", "hint": "..."}}`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Runtime readiness for Docker, QEMU, qemu-img and KVM |
| GET / POST | `/api/vms` | List VMs / create a VM |
| POST | `/api/vms/from-config` | Batch-create VMs from YAML/JSON |
| GET | `/api/vms/<name>` | Fetch one VM record |
| POST | `/api/vms/<name>/start` | Start a VM |
| POST | `/api/vms/<name>/stop` | Stop a VM |
| DELETE | `/api/vms/<name>` | Delete a stopped VM |
| GET | `/api/vms/<name>/snapshots` | List VM snapshots |
| POST | `/api/vms/<name>/snapshots/<action>` | Create, restore or delete a snapshot |
| POST | `/api/vms/<name>/clone` | Clone a stopped VM |
| GET | `/api/images` | List local Docker images |
| GET | `/api/images/search?q=<term>` | Search local images |
| GET | `/api/images/hub-search?q=<term>` | Search Docker Hub |
| POST | `/api/images/dockerfile` | Create a Dockerfile |
| POST | `/api/images/build` | Build a Docker image |
| POST | `/api/images/pull` | Pull an image |
| GET | `/api/containers` | List running containers |
| POST | `/api/containers/run` | Run a container with optional resource limits and ports |
| POST | `/api/containers/<ref>/stop` | Stop a selected container |
| GET | `/api/containers/<ref>/logs?tail=200` | Retrieve container logs |
| GET | `/api/containers/stats` | One-shot Docker stats snapshot |
| GET | `/api/overview` | Combined infrastructure overview |
| GET | `/api/metrics` | Historical telemetry |
| GET | `/api/insights` | Forecast, hot, right-size and anomaly insights |
| GET | `/api/alerts` | List alerts |
| POST | `/api/alerts/<id>/ack` | Acknowledge one alert |
| POST | `/api/alerts/ack-all` | Acknowledge all alerts |
| GET | `/api/events` | Retrieve recent audit events |
| GET | `/api/stream` | Server-Sent Events telemetry stream |

## 7. Security Controls & Input Validation

1. **No shell interpolation:** commands are passed as argument arrays; `shell=True` is not used.
2. **Strict validation:** VM names, image refs, container refs, integer ranges, CPU limits, memory formats and ports are validated.
3. **Path confinement:** Dockerfile paths are resolved and restricted to `CMS_DOCKERFILE_ROOT`, blocking traversal outside the allowed directory.
4. **Atomic VM batches:** batch provisioning validates inputs and rolls back created directories/database changes on failure.
5. **Process identity checks:** QEMU process name and VM identity are checked before signaling to reduce PID-reuse risk.
6. **Loopback default:** the server binds to `127.0.0.1`. The application is intended for local lab/demo use, not exposure to untrusted networks.

## 8. Automated Testing & Verification Results

Run from the `cms/` directory:

```bash
source .venv/bin/activate
python -m pytest -v
```

The supplied project documentation records **46 passed, 0 failed** (Python 3.12.16, pytest 9.2.0). Coverage includes validators, path traversal, shell argument enforcement, monitoring/anomaly logic, VM create/config/snapshot/clone, Dockerfile rules, image workflows, container operations and API workflows. Re-run the suite in your environment to verify the current checkout and installed dependencies.

## 9. Live Demo Runbook

1. **Overview:** show host metrics and runtime readiness indicators.
2. **VM provisioning:** create a VM interactively, upload `examples/vms.yaml`, and create a snapshot on a stopped VM.
3. **Image lifecycle:** create a Dockerfile, build an image, filter local images, search Docker Hub and pull an image.
4. **Container lifecycle:** run `nginx:alpine` with CPU/memory limits and port mapping, inspect logs and stop a container.
5. **Observability:** run the bounded load demo, inspect metrics/alerts/insights, acknowledge an alert and review the Activity Log.

## 10. Troubleshooting & Known Limitations

| Issue | Resolution |
|---|---|
| `ModuleNotFoundError: No module named 'cms'` during pytest | Run `python -m pytest -v` from the `cms/` directory. |
| Docker CLI or daemon unavailable | Install Docker, start the daemon or Docker Desktop, and verify with `docker info`. |
| QEMU binary missing | Install `qemu-system-x86` and `qemu-utils`, or configure the binary paths. |
| KVM unavailable | QEMU can use slower TCG software emulation. |
| No insights yet | Allow the sampler to collect enough samples for each statistical rule. |
| Port 5000 already in use | Stop the conflicting process or change the port in `run.py`. |

**Known architectural limitations:** single-host loopback design; no login/RBAC/CSRF/TLS; QEMU x86_64 target; basic user-mode SSH forwarding rather than full virtual networking; heuristic (non-ML) insights; external dependency on Docker Hub reachability and rate limits.
