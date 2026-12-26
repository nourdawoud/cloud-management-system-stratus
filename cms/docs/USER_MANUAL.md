# User Manual — Northstar Cloud Management System

## 1. Purpose

Northstar is a local management interface for QEMU virtual machines and Docker workloads. It also collects infrastructure telemetry, creates alerts, surfaces explainable capacity insights, and records administrative actions.

## 2. Prerequisites

- Python 3.10 or newer.
- Docker Engine or Docker Desktop with the Docker daemon running for image/container operations.
- `qemu-img` and `qemu-system-x86_64` for VM creation and lifecycle operations.
- Linux with `/dev/kvm` for hardware-assisted virtualization. If KVM is unavailable, QEMU may use TCG software emulation.

The Overview page shows whether Docker CLI, QEMU, qemu-img, and KVM are available. A missing dependency disables the corresponding real operation; it is not silently simulated.

## 3. Install and launch

### Ubuntu / Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip qemu-system-x86 qemu-utils docker.io
cd cms
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000`.

### Windows PowerShell

```powershell
cd cms
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py run.py
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. Docker Desktop must be running. For QEMU/KVM VM lifecycle, use a Linux host/VM with supported virtualization access; Windows does not provide Linux `/dev/kvm` directly.

Stop the web server with `Ctrl+C`.

## 4. Overview

The Overview page displays:
- Host CPU and memory utilization.
- VM inventory and running count.
- Running Docker containers.
- CPU and memory history for the last five minutes.
- Runtime readiness for Docker, QEMU, qemu-img, and KVM.
- Recent alerts and operational insights.

Telemetry is sampled in the background at the configured interval (default two seconds). On first launch, allow several samples to accumulate before interpreting charts or anomaly insights.

For a controlled demonstration, **Run bounded load demo** starts an Alpine container named `cms-demo-load` with a one-CPU limit and 64 MB memory limit. It is intended to produce a visible container CPU signal and demonstrate the alert pipeline. Select **Stop demo** to stop and remove it. This requires a working Docker daemon and the ability to pull `alpine:latest`; do not leave the load generator running after the demonstration.

## 5. Virtual machines

### Create interactively

1. Open **Virtual machines**.
2. Select **Create VM**.
3. Enter a unique name, vCPU count, memory in MB, disk in GB, and optionally an existing ISO path.
4. Select **Create instance**.
5. Confirm the VM appears in the inventory as `stopped`.

The application creates a QCOW2 disk using `qemu-img`. The VM is not automatically started. Select **Start** to launch QEMU.

### Create from a configuration file

1. Prepare YAML or JSON. A sample YAML file is available at `examples/vms.yaml`.
2. Open **Virtual machines** and select **Upload config**.
3. Choose the file. The application validates the entire batch before creating disks.
4. Confirm all created VMs appear in the inventory.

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
```

JSON is also accepted with the same field names. Unknown fields, duplicate names, invalid resource ranges, and missing ISO files are rejected. If disk provisioning fails partway through a batch, created directories are removed and no VM metadata is committed.

### Start, stop, snapshots, clone, delete

- **Start** launches the VM in the background. QEMU logs are written beside the VM disk as `qemu.log`.
- **Stop** sends a graceful termination signal and escalates if the process does not exit within the timeout.
- **Snapshots** creates an internal QCOW2 snapshot. The VM must be stopped.
- **Delete** removes the VM's disk directory and inventory row. The VM must be stopped.

QEMU uses KVM acceleration when `/dev/kvm` is accessible; otherwise it uses TCG. Software emulation can be considerably slower. An optional ISO is attached as installation media. SSH port forwarding is bound to `127.0.0.1`; the guest must have an SSH server installed for it to be useful.

## 6. Docker image registry

### Create a Dockerfile

1. Open **Image Registry**.
2. Select **New Dockerfile**.
3. Enter a path relative to the configured Dockerfile workspace, for example `web/Dockerfile`.
4. Enter Dockerfile contents. A valid Dockerfile must include a `FROM` instruction.
5. Select **Save Dockerfile**.

The path is resolved and constrained to the configured Dockerfile root to prevent path traversal.

### Build an image

1. Enter the Dockerfile path, such as `web/Dockerfile`.
2. Enter an image tag, such as `northstar/web:1.0`.
3. Select **Build image**.
4. Review the build log and verify the image appears in Local Images.

The Docker build context is the Dockerfile's parent directory. Files referenced by `COPY` or `ADD` must be inside that context.

### List and search local images

Local Images displays repository, tag, image ID, size, and creation age. Use the search field to filter by repository or tag.

### Search Docker Hub and pull

1. Enter a term, such as `nginx`, in Explore Docker Hub.
2. Select **Search**.
3. Review image name, description, star count, and official-image marker.
4. Select **Pull** to download the `latest` tag for the selected result. To pull another tag, use the API or CLI with an explicit `name:tag` reference.

## 7. Containers

### Run a container

1. Open **Containers** and select **Run container**.
2. Enter an existing local image reference or a Docker Hub image reference.
3. Optionally enter a container name, CPU limit, memory limit, and host:container port mapping.
4. Select **Deploy container**.

Docker may pull an image automatically if it is not present locally. Limits are optional. Example: CPU `1.0`, memory `512m`, port `8080:80`.

### List, inspect logs, and stop

The Containers page lists running containers with ID, name, image, status, and ports. Select **Logs** to retrieve the latest 100 lines. Select **Stop** to stop a selected container.

## 8. Metrics, alerts, and insights

### Metrics & insights

The page shows host CPU/memory history and current CPU, memory, and disk utilization. Time windows can be changed to 5 minutes, 15 minutes, or one hour.

### Alert rules

Default alert thresholds are configured in `cms/config.py`:
- CPU at or above 85% for three consecutive samples → warning.
- Memory at or above 90% → critical.
- Disk at or above 90% → critical.
- VM process exit → critical.
- Statistical CPU/memory spikes → informational anomaly alert.

Alert cooldown suppresses duplicates for the configured interval. Thresholds can be tuned in the configuration class.

### Explainable insights

- Memory forecast: least-squares trend of host memory over recent samples; it projects a near-term exhaustion time only when the trend is rising and the estimate is within two hours.
- Right-sizing: workloads with enough samples and low average CPU may be oversized.
- Hot workload: sustained high average CPU suggests reviewing limits or adding capacity.
- Anomaly: a z-score spike relative to a recent baseline, with a minimum absolute change to avoid flagging tiny variations.

These are operational heuristics, not machine-learning guarantees. They are advisory; validate the context before taking action.

### Acknowledge alerts

Open **Alerts** and select **Acknowledge** on an event, or choose **Acknowledge all**. Use **Unacknowledged only** to filter the list.

## 9. Activity log

The Activity Log records control-plane actions, targets, details, timestamps, and success/failure state. It is useful for explaining what happened during a demonstration and for tracing failed requests.

## 10. CLI alternative

Run:

```bash
python cli.py
```

The interactive menu covers VM creation from prompts/config file and all mandatory Docker operations: create Dockerfile, build image, list images, list running containers, stop a container, search local images, search Docker Hub, and pull an image.

## 11. API quick reference

All API responses use `{ "ok": true, "data": ... }` on success and a structured `error` object on failure.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Runtime readiness |
| GET/POST | `/api/vms` | List/create VM |
| POST | `/api/vms/from-config` | Upload or submit YAML/JSON config |
| POST | `/api/vms/<name>/start` | Start VM |
| POST | `/api/vms/<name>/stop` | Stop VM |
| DELETE | `/api/vms/<name>` | Delete stopped VM |
| POST | `/api/images/dockerfile` | Create Dockerfile `{path,content}` |
| POST | `/api/images/build` | Build `{dockerfile,tag}` |
| GET | `/api/images` | List local images |
| GET | `/api/images/search?q=nginx` | Search local images |
| GET | `/api/images/hub-search?q=nginx` | Search Docker Hub |
| POST | `/api/images/pull` | Pull `{image}` |
| GET | `/api/containers` | List running containers |
| POST | `/api/containers/run` | Run `{image,name?,cpus?,memory?,ports?}` |
| POST | `/api/containers/<ref>/stop` | Stop container |
| GET | `/api/containers/<ref>/logs` | Read logs |
| GET | `/api/overview` | Current overview snapshot |
| GET | `/api/metrics?scope=host&ref=host&window=300` | Metric history |
| GET | `/api/insights` | Derived insights |
| GET | `/api/alerts` | Alert history |
| POST | `/api/alerts/<id>/ack` | Acknowledge alert |
| POST | `/api/alerts/ack-all` | Acknowledge all alerts |
| GET | `/api/events` | Audit history |
| GET | `/api/stream` | Server-sent telemetry stream |

## 12. Troubleshooting

- **Docker CLI unavailable:** install Docker and ensure `docker` is on PATH.
- **Docker daemon unavailable:** start Docker Desktop or `sudo systemctl start docker`; confirm `docker info` works in the same terminal user context.
- **Permission denied on Docker socket:** ensure the user has appropriate Docker access; adding a user to the `docker` group is effectively granting root-equivalent host control.
- **QEMU binary unavailable:** install `qemu-system-x86` and `qemu-utils` on Ubuntu, or set `CMS_QEMU` / `CMS_QEMU_IMG` to the correct binary names/paths.
- **KVM unavailable:** check `/dev/kvm` and host virtualization settings. QEMU may use TCG but will be slower.
- **VM start fails:** inspect `vms/<vm-name>/qemu.log`; verify the ISO path and available resources.
- **Docker build fails:** verify Dockerfile syntax and that all `COPY`/`ADD` sources are inside the Dockerfile's parent build context.
- **No insights yet:** allow the sampler to collect a sufficient history window; right-sizing and anomaly rules intentionally require minimum sample counts.
- **Port 5000 in use:** stop the other process or edit `run.py` to use a different local port.

## 13. Safe operation

The application is intended for local demonstration. It does not include login or role-based authorization. Keep it bound to loopback. Docker socket access is powerful. Do not run untrusted Dockerfiles or images. Use trusted ISO files and keep VM resource limits within host capacity.
