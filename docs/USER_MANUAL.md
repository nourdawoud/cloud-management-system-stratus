# STRATUS Cloud Management System — User Manual

**Course Project — Cloud Computing**

**Team Members:**

- Abdalla Hassanien
- Omar Elnabwy
- Omar Abdellhameed
- Nour Hassan
- Islam Mahmoud
- Youssef Adly

**Version:** 1.0  
**Date:** December 2026

---

## Table of Contents

- [STRATUS Cloud Management System — User Manual](#stratus-cloud-management-system--user-manual)
  - [Table of Contents](#table-of-contents)
  - [1. Introduction](#1-introduction)
  - [2. Prerequisites](#2-prerequisites)
  - [3. Installation and Launch](#3-installation-and-launch)
    - [3.1 Ubuntu / Linux](#31-ubuntu--linux)
    - [3.2 Windows (PowerShell)](#32-windows-powershell)
    - [3.3 Open the Application](#33-open-the-application)
  - [4. Interface Overview](#4-interface-overview)
  - [5. Overview Page](#5-overview-page)
    - [Bounded load demo](#bounded-load-demo)
  - [6. Virtual Machines](#6-virtual-machines)
    - [6.1 Create a VM interactively](#61-create-a-vm-interactively)
    - [6.2 Create VMs from a configuration file](#62-create-vms-from-a-configuration-file)
    - [6.3 Start, stop, snapshots, clone, delete](#63-start-stop-snapshots-clone-delete)
  - [7. Image Registry](#7-image-registry)
    - [7.1 Create a Dockerfile](#71-create-a-dockerfile)
    - [7.2 Build an image](#72-build-an-image)
    - [7.3 List and search local images](#73-list-and-search-local-images)
    - [7.4 Search Docker Hub and pull an image](#74-search-docker-hub-and-pull-an-image)
    - [7.5 Image Registry test entries](#75-image-registry-test-entries)
  - [8. Containers](#8-containers)
    - [8.1 Run a container](#81-run-a-container)
    - [8.2 List, logs, and stop](#82-list-logs-and-stop)
  - [9. Metrics and Insights](#9-metrics-and-insights)
    - [9.1 Metrics](#91-metrics)
    - [9.2 Explainable insights](#92-explainable-insights)
  - [10. Alerts](#10-alerts)
    - [10.1 Alert rules](#101-alert-rules)
    - [10.2 Acknowledge alerts](#102-acknowledge-alerts)
  - [11. Activity Log](#11-activity-log)
  - [12. CLI Alternative](#12-cli-alternative)
  - [13. Configuration Reference](#13-configuration-reference)
  - [14. API Quick Reference](#14-api-quick-reference)
  - [15. Troubleshooting](#15-troubleshooting)
  - [16. Safe Operation and Limitations](#16-safe-operation-and-limitations)
  - [17. Quick Demo Checklist](#17-quick-demo-checklist)

---

## 1. Introduction

STRATUS is a local Cloud Management System for managing **QEMU virtual machines** and **Docker workloads** from a single browser dashboard. It lets you:

- Create and manage QEMU virtual machines interactively or from a configuration file.
- Create Dockerfiles, build Docker images, list and search local images, search Docker Hub, and pull images.
- Run Docker containers, inspect their logs, and stop them.
- View live host, VM, and container telemetry.
- Receive threshold and anomaly alerts, acknowledge them, and review capacity insights.
- Review an audit trail of operations in the Activity Log.

The application is intended for local use and demonstration on a single machine. It is not designed to be exposed to an untrusted network.

---

## 2. Prerequisites

- **Python 3.10 or newer**
- **Docker Engine or Docker Desktop** with the Docker daemon running (needed for all image and container operations)
- **QEMU** (`qemu-system-x86_64`) and **qemu-img** (needed for VM creation and lifecycle operations)
- **Linux with `/dev/kvm`** for hardware-accelerated virtualization; without KVM, QEMU falls back to slower TCG software emulation
- Network access for Docker Hub search and image pulls

The **Overview** page displays runtime readiness for Docker, QEMU, qemu-img, and KVM. If a dependency is missing, the related real operation is unavailable and the application reports the problem instead of simulating success.

---

## 3. Installation and Launch

### 3.1 Ubuntu / Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip qemu-system-x86 qemu-utils docker.io
sudo usermod -aG docker "$USER"   # log out and back in after this change

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

### 3.2 Windows (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py run.py
```

If PowerShell blocks activation, run once in the current window:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**Docker Desktop must be running** for image and container operations. QEMU/KVM VM lifecycle operations are best demonstrated on a Linux host or Linux VM/WSL2 with virtualization access; Windows does not provide Linux `/dev/kvm` directly.

### 3.3 Open the Application

Open your browser at:

```
http://127.0.0.1:5000
```

Stop the server with `Ctrl+C`.

---

## 4. Interface Overview

The left sidebar contains the main pages:

| Page | Purpose |
|---|---|
| **Overview** | Host telemetry, VM/container counts, readiness checks, recent alerts and insights |
| **Virtual machines** | Create, start, stop, snapshot, clone, and delete QEMU VMs |
| **Containers** | Run, list, view logs, and stop Docker containers |
| **Image registry** | Create Dockerfiles, build images, manage local images, search Docker Hub, and pull |
| **Metrics & insights** | CPU/memory charts, derived insights, and metric windows |
| **Alerts** | Threshold and anomaly alerts with acknowledgement controls |
| **Activity log** | Audit trail of control-plane operations |

The dashboard uses success and error toasts to confirm actions or report validation/backend problems. The top bar includes a page refresh control.

---

## 5. Overview Page

The **Overview** page shows:

- Host CPU and memory utilization.
- VM inventory and running count.
- Running Docker containers.
- CPU and memory history for the last five minutes.
- Runtime readiness for Docker, QEMU, qemu-img, and KVM.
- Recent alerts and operational insights.

Telemetry is sampled in the background at the configured interval (default: every 2 seconds). After first launch, allow several samples to accumulate before interpreting charts or insights.

![STRATUS Overview dashboard](images/overview.png)

*Figure — Overview dashboard with host telemetry, runtime readiness, recent alerts, and capacity recommendations.*

### Bounded load demo

For a controlled demonstration, **Run bounded load demo** starts an Alpine container named `cms-demo-load` with a one-CPU limit and a 64 MB memory limit. It produces a visible container CPU signal for demonstrating the alert pipeline.

Select **Stop demo** to stop and remove it. Do not leave the load generator running after the demonstration.

> Requires a working Docker daemon and the ability to pull `alpine:latest`.

---

## 6. Virtual Machines

![STRATUS Virtual machines inventory](images/virtual-machines.png)

*Figure — Virtual machines inventory showing resources, state, and lifecycle actions.*

### 6.1 Create a VM interactively

1. Open **Virtual machines**.
2. Select **Create VM**.
3. Enter:
   - Unique name (for example `web-01`)
   - vCPU count
   - Memory in MB
   - Disk size in GB
   - Optional existing ISO path
4. Select **Create instance**.
5. Confirm the VM appears in the inventory with status `stopped`.

![Provision virtual machine dialog](images/create-vm.png)

*Figure — Create VM dialog with instance name, vCPU, memory, disk, and optional boot ISO fields.*

The application creates a QCOW2 disk using `qemu-img`. The VM is not started automatically.

**Server-side limits:**

| Resource | Allowed range |
|---|---|
| vCPUs | 1 – 16 |
| Memory | up to 32,768 MB |
| Disk | up to 500 GB |

### 6.2 Create VMs from a configuration file

1. Prepare a YAML or JSON file. A sample is available at `examples/vms.yaml`.
2. Open **Virtual machines** and select **Upload config**.
3. Choose the file. The entire batch is validated before any disks are created.
4. Confirm the created VMs appear in the inventory.

Example YAML:

```yaml
vms:
  - name: web-01
    vcpus: 2
    memory_mb: 2048
    disk_gb: 20
  - name: cache-01
    vcpus: 1
    memory_mb: 1024
    disk_gb: 10
    # iso: /absolute/path/to/linux-installer.iso
```

JSON is accepted with the same field names. Invalid fields, duplicate names, out-of-range values, or missing ISO files reject the whole batch. If disk provisioning fails partway through, created directories are removed and no VM records are saved.

### 6.3 Start, stop, snapshots, clone, delete

- **Start** — launches QEMU in the background. QEMU logs are written beside the VM disk as `qemu.log`.
- **Stop** — sends a graceful termination signal and escalates if QEMU does not exit within the timeout.
- **Snapshots** — creates an internal QCOW2 snapshot; the VM must be stopped.
- **Clone** — creates a backed-file clone of an existing VM.
- **Delete** — removes the VM directory and inventory row; the VM must be stopped.

QEMU uses KVM when `/dev/kvm` is accessible; otherwise it uses slower TCG emulation. An optional ISO is attached as installation media. SSH port forwarding is bound to `127.0.0.1`; the guest must have an SSH server installed for it to work.

---

## 7. Image Registry

Open **Image registry** from the left sidebar. The page is organized into **Local images**, **Explore Docker Hub**, and **Build an image** areas.

![STRATUS Image registry](images/image-registry.png)

*Figure — Image registry showing local images, Docker Hub search results, and the image build panel.*

### 7.1 Create a Dockerfile

1. Click **＋ New Dockerfile** (top-right of the page).
2. In the **Create Dockerfile** modal, fill in:
   - **Save path** — a path relative to the configured Dockerfile workspace, for example `sample-app/Dockerfile` or `myapp/Dockerfile`. Default: `sample-app/Dockerfile`.
   - **Dockerfile contents** — the Dockerfile text.
3. Click **Save Dockerfile**.

![Create Dockerfile dialog](images/create-dockerfile.png)

*Figure — Create Dockerfile dialog with the save path and Dockerfile contents fields.*

Rules enforced by the server:

- Contents must not be empty.
- Contents must be at most 64 KB.
- Contents must contain a `FROM` instruction.
- The path must stay inside the Dockerfile workspace (`dockerfiles/` by default); traversal such as `../outside/Dockerfile` is rejected.
- If the path is an existing folder, the filename `Dockerfile` is appended.
- If the file already exists, saving returns a **409 conflict** unless overwrite is explicitly requested through the API (`overwrite: true`). The GUI modal has no overwrite checkbox.
- Parent folders are created automatically.

Recommended test contents:

```
FROM python:3.12-slim
WORKDIR /app
COPY . .
CMD ["python", "-m", "http.server", "8080"]
```

After a successful save you should see:

- A toast: **Dockerfile saved**
- The build log area showing `Saved <path> (<bytes> bytes)`
- The **Dockerfile path** field in the Build panel automatically filled with the saved path

### 7.2 Build an image

1. In the **Build an image** panel, confirm or enter the **Dockerfile path** (for example `myapp/Dockerfile`).
2. Enter **Image name and tag** — lowercase repository with optional tag, for example:
   - `northstar/demo:1.0`
   - `team/app:v2`
3. Click **Build image**.

The image tag must follow the safe image-reference rules: lowercase repository parts, optional tag, only letters, digits, dots, underscores, hyphens, and slashes; no spaces, semicolons, or leading dash.

The build uses the Dockerfile's parent directory as the build context, so files referenced by `COPY` or `ADD` must be inside that folder. Build logs appear in the log box, a toast confirms **Built `<tag>`**, and the Local images list is refreshed.

If the base image is not available locally, Docker pulls it automatically (requires network access).

### 7.3 List and search local images

The **Local images** panel lists local Docker images with repository, tag, image ID, creation age, and size.

- **Search:** enter a term in **Filter by repository or tag** and click **Search**.
  - Repository search: `northstar`, `demo`, `northstar/demo`
  - Repository and tag search: `demo:1.0`
  - Matching is case-insensitive substring filtering.
- **Refresh:** click **Refresh ↻** to reload the full image list.
- A blank search is rejected by validation; use **Refresh ↻** to restore the full list.

### 7.4 Search Docker Hub and pull an image

1. In **Explore Docker Hub**, enter a search term such as `nginx`, `alpine`, or `redis`.
2. Click **Search**.
3. Review the results: image name, description, star count, and an official-image marker (✓) where applicable.
4. Click **Pull** on a result to download `image:latest` (the Pull button sends the result name with `:latest`).
5. A toast confirms **Image pulled**, and the image appears in **Local images** after refresh.

Notes:

- Docker Hub search only queries the registry; it does not download anything.
- Pulling requires network access.
- To pull a specific non-latest tag, use the API or CLI with an explicit `name:tag` reference, for example `nginx:1.27`.
- Searching requires a non-empty search term.

### 7.5 Image Registry test entries

| Action | Test entry | Expected result |
|---|---|---|
| Create Dockerfile path | `myapp/Dockerfile` | File created inside `dockerfiles/myapp/Dockerfile` |
| Create Dockerfile path (nested) | `team/web/Dockerfile` | Nested folders created automatically |
| Dockerfile contents | The 4-line Python example in §7.1 | Save succeeds |
| Duplicate path | Save `myapp/Dockerfile` again | 409 conflict error toast |
| Traversal path | `../outside/Dockerfile` | 422 validation error |
| Content without `FROM` | `RUN echo hi` | 422 validation error |
| Empty contents | *(blank)* | 422 validation error |
| Build Dockerfile path | `myapp/Dockerfile` | — |
| Build tag | `northstar/demo:1.0` | Toast: Built northstar/demo:1.0 |
| Invalid build tag | `MyApp:1.0` or `bad tag` | 422 validation error |
| Local search | `northstar` or `demo:1.0` | Displays `northstar/demo:1.0` |
| Hub search | `nginx` | List of Docker Hub results with Pull buttons |
| Pull | Click **Pull** on official `nginx` result | `nginx:latest` appears locally after refresh |

---

## 8. Containers

![STRATUS Containers page](images/containers.png)

*Figure — Containers page showing running workloads, images, status, ports, and actions.*

### 8.1 Run a container

1. Open **Containers** and select **Run container**.
2. Enter an existing local image reference or a Docker Hub image reference.
3. Optionally enter:
   - Container name
   - CPU limit (for example `1.0`)
   - Memory limit (for example `512m`)
   - Port mapping (for example `8080:80`)
4. Select **Deploy container**.

![Run a container dialog](images/run-container.png)

*Figure — Run a container dialog with image reference, container name, resource limits, and port mapping.*

If the image is not present locally, Docker may pull it automatically (requires network access).

### 8.2 List, logs, and stop

The **Containers** page lists running containers with ID, name, image, status, and ports.

- Select **Logs** on a container to view its latest output.
- Select **Stop** on a container to stop it.
- Container resource statistics are available through the stats endpoint and telemetry views.

![Container logs dialog](images/container-logs.png)

*Figure — Container logs dialog displaying recent output for a selected container.*

---

## 9. Metrics and Insights

### 9.1 Metrics

The **Metrics & insights** page shows host CPU/memory history and current CPU, memory, and disk utilization. Time windows can be switched between 5 minutes, 15 minutes, and 1 hour.

![Metrics and insights page](images/metrics-insights.png)

*Figure — Metrics & insights page with host utilization history, live capacity bars, and operational insights.*

### 9.2 Explainable insights

- **Memory forecast** — least-squares trend of host memory over recent samples; it projects a near-term exhaustion time only when memory is trending upward and the estimate is within two hours.
- **Right-sizing** — workloads with enough samples and low average CPU may be oversized.
- **Hot workload** — sustained high average CPU suggests reviewing container limits or adding capacity.
- **Anomaly** — a z-score spike relative to a recent baseline, with a minimum absolute change to avoid flagging tiny variations.

These are advisory operational heuristics, not machine-learning guarantees. Validate the context before acting on them.

---

## 10. Alerts

### 10.1 Alert rules

Default thresholds are configured in `cms/config.py`:

| Condition | Severity |
|---|---|
| Host CPU ≥ 85% for 3 consecutive samples | Warning |
| Host memory ≥ 90% | Critical |
| Disk utilization ≥ 90% | Critical |
| VM process exit | Critical |
| Statistical CPU/memory spike (anomaly) | Informational |

A cooldown interval (default 120 seconds) suppresses duplicate alerts. Thresholds are configurable in the configuration class.

### 10.2 Acknowledge alerts

1. Open **Alerts**.
2. Select **Acknowledge** on an alert, or **Acknowledge all**.
3. Use **Unacknowledged only** to filter the list.

Alerts persist in SQLite, so acknowledgement state survives page reloads and restarts.

![Alerts page](images/alerts.png)

*Figure — Alerts page showing incident history, acknowledgement actions, and filtering controls.*

---

## 11. Activity Log

The **Activity Log** records control-plane actions with timestamp, action, target, detail, and success/failure state.

![Activity log page](images/activity-log.png)

*Figure — Activity log audit trail with operation, target, detail, and result columns.*

Example image-related entries:

| Action | Target | Detail |
|---|---|---|
| `dockerfile.create` | Saved Dockerfile path | Byte count |
| `image.build` | Image tag | Dockerfile path |
| `image.pull` | Image reference | — |

Container, VM, and alert operations are also recorded. The log is useful for tracing what happened during a demonstration and for diagnosing failed requests.

---

## 12. CLI Alternative

Run:

```bash
python cli.py
```

The interactive terminal menu covers:

- VM creation from prompts
- VM creation from a configuration file
- Creating a Dockerfile
- Building an image
- Listing Docker images
- Listing running containers
- Stopping a container
- Searching local images
- Searching Docker Hub
- Pulling an image

![Interactive terminal CLI](images/cli.png)

*Figure — Interactive terminal CLI showing the menu for VM, image, and container workflows.*

---

## 13. Configuration Reference

Copy `.env.example` as a reference and export variables in your shell before launching. **The application does not automatically load `.env` files.**

| Variable | Default | Purpose |
|---|---|---|
| `CMS_DB` | `./data/cms.db` | SQLite database path |
| `CMS_VM_DIR` | `./vms` | VM disks and QEMU logs |
| `CMS_DOCKERFILE_ROOT` | `./dockerfiles` | Allowed Dockerfile workspace |
| `CMS_QEMU` | `qemu-system-x86_64` | QEMU system binary |
| `CMS_QEMU_IMG` | `qemu-img` | QEMU disk utility |
| `CMS_METRIC_INTERVAL` | `2` | Background telemetry sampling interval (seconds) |
| `CMS_METRIC_RETENTION` | `3600` | Metric history retention (seconds) |
| `CMS_CMD_TIMEOUT` | `30` | Default command timeout (seconds) |
| `CMS_SAMPLER` | `1` | Set to `0` to disable background telemetry sampling |

Windows PowerShell example:

```powershell
$env:CMS_DOCKERFILE_ROOT = "C:\Projects\Cloud Project\cloud-management-system-stratus\dockerfiles"
python run.py
```

---

## 14. API Quick Reference

All API responses use:

- Success: `{ "ok": true, "data": ... }`
- Failure: `{ "ok": false, "error": { "code": ..., "message": ..., "hint": ... } }`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Runtime readiness |
| GET | `/api/vms` | List VMs |
| POST | `/api/vms` | Create VM interactively |
| POST | `/api/vms/from-config` | Create VMs from YAML/JSON configuration |
| GET | `/api/vms/<name>` | Get one VM |
| POST | `/api/vms/<name>/start` | Start VM |
| POST | `/api/vms/<name>/stop` | Stop VM |
| DELETE | `/api/vms/<name>` | Delete stopped VM |
| GET | `/api/vms/<name>/snapshots` | List VM snapshots |
| POST | `/api/vms/<name>/snapshots/<action>` | Snapshot action |
| POST | `/api/vms/<name>/clone` | Clone VM |
| POST | `/api/images/dockerfile` | Create Dockerfile `{path, content, overwrite?}` |
| POST | `/api/images/build` | Build image `{dockerfile, tag}` |
| GET | `/api/images` | List local Docker images |
| GET | `/api/images/search?q=nginx` | Search local images |
| GET | `/api/images/hub-search?q=nginx` | Search Docker Hub |
| POST | `/api/images/pull` | Pull image `{image}` |
| GET | `/api/containers` | List running containers |
| POST | `/api/containers/run` | Run container `{image, name?, cpus?, memory?, ports?}` |
| POST | `/api/containers/<ref>/stop` | Stop container |
| GET | `/api/containers/<ref>/logs` | Read container logs |
| GET | `/api/containers/stats` | Container resource stats |
| GET | `/api/overview` | Current overview snapshot |
| GET | `/api/metrics?scope=host&ref=host&window=300` | Metric history |
| GET | `/api/insights` | Derived capacity/workload insights |
| GET | `/api/alerts` | Alert history |
| POST | `/api/alerts/<id>/ack` | Acknowledge one alert |
| POST | `/api/alerts/ack-all` | Acknowledge all alerts |
| GET | `/api/events` | Audit history |
| GET | `/api/stream` | Server-sent telemetry stream |
| POST | `/api/demo/load` | Start bounded demo load container |
| POST | `/api/demo/stop` | Stop and remove demo load container |

**Error status codes:**

| Status | Meaning |
|---|---|
| 400 | Bad request |
| 404 | Resource not found |
| 409 | Conflict (for example, duplicate Dockerfile or VM name) |
| 422 | Validation failed (invalid input) |
| 500 | Command failed or timed out |
| 503 | Backend unavailable (Docker CLI/daemon or QEMU missing/unreachable) |

Example requests (PowerShell):

```powershell
curl.exe -s "http://127.0.0.1:5000/api/images"
curl.exe -s "http://127.0.0.1:5000/api/images/search?q=northstar:1.0"
curl.exe -s -X POST "http://127.0.0.1:5000/api/images/pull" -H "Content-Type: application/json" -d "{\"image\":\"nginx:latest\"}"
```

---

## 15. Troubleshooting

| Problem | Solution |
|---|---|
| **Docker CLI unavailable** | Install Docker and make sure `docker` is on `PATH`; reopen the terminal. |
| **Docker daemon unavailable** | Start Docker Desktop (or `sudo systemctl start docker` on Linux) and confirm `docker info` works in the same terminal user context. |
| **Permission denied on Docker socket** | Ensure your user has Docker access (for example, membership in the `docker` group). Log out and back in after changing groups. |
| **QEMU binary unavailable** | Install `qemu-system-x86` and `qemu-utils` on Ubuntu, or set `CMS_QEMU` / `CMS_QEMU_IMG` correctly. |
| **KVM unavailable** | Check `/dev/kvm` and host virtualization settings. QEMU can still run with slower TCG emulation. |
| **VM start fails** | Inspect `vms/<vm-name>/qemu.log`; verify the ISO path and available host resources. |
| **Docker build fails** | Verify Dockerfile syntax and ensure all `COPY`/`ADD` source files are inside the Dockerfile's parent folder (the build context). |
| **Docker Hub search or pull fails** | Check network connectivity and Docker Hub rate limits; local create/build/list/search still work without internet. |
| **“Dockerfile already exists” (409)** | Use a different path, delete the existing file, or send `overwrite: true` through the API. |
| **Empty local search error** | Enter a search term or click **Refresh ↻** to reload the full image list. |
| **No insights yet** | Wait for the telemetry sampler to collect enough samples; insight rules require minimum sample counts. |
| **Port 5000 already in use** | Stop the other process using port 5000 or edit `run.py` to bind another local port. |
| **Browser shows stale data** | Use the top-bar refresh control or press `F5`. |

---

## 16. Safe Operation and Limitations

- STRATUS is designed for local demonstration on a single host. It does **not** include login, role-based authorization, or CSRF protection.
- Keep the server bound to loopback (`127.0.0.1`). Do not expose it to an untrusted network.
- Docker daemon access is highly privileged; users who can control the Docker socket can effectively control the host.
- Do not run untrusted Dockerfiles or images.
- Use trusted ISO files and keep VM resource requests within host capacity.
- VM networking uses QEMU user networking with localhost SSH forwarding; it is not a full virtual network manager.
- Insights and alerts are explainable heuristics and advisory signals, not guaranteed forecasts or automatic scaling.
- Container/image integration requires Docker and network access where images are not already cached.
- QEMU/KVM VM lifecycle features require Linux virtualization support for best results.

---

## 17. Quick Demo Checklist

1. Open **Overview** and explain readiness checks and live host telemetry.
2. Provision a VM interactively; upload `examples/vms.yaml` to show configuration-driven provisioning.
3. Open **Image registry**:
   - **＋ New Dockerfile** → save `sample-app/Dockerfile` with the Python example.
   - Enter tag `northstar/demo:1.0` → **Build image** → review build log.
   - Search Local images for `northstar` → confirm `northstar/demo 1.0`.
   - Search Docker Hub for `nginx` → **Pull** official `nginx:latest`.
4. Open **Containers** → run a container from `nginx:latest` with CPU/memory limits → view **Logs** → **Stop**.
5. Show **Metrics & insights** chart and explanations.
6. Optionally run **Run bounded load demo** from Overview, observe an alert, acknowledge it, and select **Stop demo**.
7. Open **Activity log** to show recorded operations.

---

*End of User Manual*
