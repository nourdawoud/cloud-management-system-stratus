# Northstar — Cloud Management System

A local cloud control plane for **QEMU virtual machines** and **Docker workloads**, with host/workload telemetry, threshold alerts, anomaly detection, capacity insights, and an audit trail.

> This is a course project, not a hardened multi-tenant cloud service. The default server binds to `127.0.0.1`. Do not expose it to an untrusted network without adding authentication, authorization, CSRF protection, TLS, and an operational security review.

## Course requirement coverage

| Official requirement | Implementation |
|---|---|
| Create a VM from interactive input | Dashboard form and `python cli.py` interactive menu; QEMU QCOW2 disk provisioning |
| Create VM(s) from a configuration file | YAML or JSON upload/API/CLI; batch validation and rollback on provisioning failure |
| Create a Dockerfile at a requested path with supplied contents | Image Registry → New Dockerfile; path constrained to `CMS_DOCKERFILE_ROOT` |
| Build an image using a selected Dockerfile and name/tag | Image Registry build workflow |
| List all local Docker images | Local image registry |
| List running containers | Containers page |
| Stop a selected container | Containers page / API / CLI |
| Search local images by name/tag | Local registry search |
| Search Docker Hub | Public registry search through Docker CLI |
| Pull an image from Docker Hub | Registry search result Pull action / API / CLI |
| User Manual | `docs/USER_MANUAL.md` |
| Project and Testing Report | `docs/PROJECT_AND_TESTING_REPORT.md` |

## Architecture at a glance

Browser (HTML/CSS/vanilla JS) → Flask JSON API → service modules → safe subprocess gateway → QEMU/Docker CLI. SQLite stores VM metadata, metric history, alerts, and audit events. A background sampler collects host, VM, and container telemetry. See `docs/ARCHITECTURE.md`.

## Requirements

- Python 3.10+
- Docker Engine / Docker Desktop with its daemon running for Docker operations
- `qemu-img` and `qemu-system-x86_64` for VM provisioning and runtime
- Linux with `/dev/kvm` for hardware acceleration; without KVM, QEMU uses TCG software emulation (slower)

Docker and QEMU are external system dependencies. Installing Python packages does not install these runtimes.

## Run on Ubuntu / Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip qemu-system-x86 qemu-utils docker.io
sudo usermod -aG docker "$USER"   # log out/in after this change

cd cms
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000`.

## Run on Windows

The web application can run in PowerShell with Python, but QEMU/KVM VM operations are best demonstrated in Ubuntu or WSL2 with supported virtualization access. Docker Desktop must be running for Docker operations.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py run.py
```

Open `http://127.0.0.1:5000`.

## Optional configuration

Copy `.env.example` as a reference and export the variables in your shell. The application does not automatically load `.env` files.

| Variable | Default | Purpose |
|---|---|---|
| `CMS_DB` | `./data/cms.db` | SQLite database path |
| `CMS_VM_DIR` | `./vms` | VM disks and QEMU logs |
| `CMS_DOCKERFILE_ROOT` | `./dockerfiles` | Allowed Dockerfile workspace |
| `CMS_QEMU` | `qemu-system-x86_64` | QEMU system binary |
| `CMS_QEMU_IMG` | `qemu-img` | QEMU disk utility |
| `CMS_METRIC_INTERVAL` | `2` | Sampler interval in seconds |
| `CMS_METRIC_RETENTION` | `3600` | Metric retention in seconds |
| `CMS_SAMPLER` | `1` | Set to `0` to disable background sampling |

## CLI and API

Run `python cli.py` for the interactive terminal menu. The web UI uses the `/api` endpoints; endpoint details and example payloads are in `docs/USER_MANUAL.md`.

## Tests

```bash
python -m pip install -r requirements.txt
pytest -q
```

The automated suite mocks external Docker/QEMU commands for deterministic service/API tests. It does not replace integration tests on a machine with Docker and QEMU installed. Record actual test output and live-demo evidence in the project report; do not claim integration tests passed unless they were run on the target machine.

## Live demo sequence

1. Open Overview and explain the service-readiness checks and real host telemetry.
2. Provision a VM interactively; upload `examples/vms.yaml` to show config-driven provisioning.
3. Create `examples/Dockerfile`, build `northstar/demo:1.0`, and verify it in Local Images.
4. Search Docker Hub for `nginx`, pull `nginx:latest`, and launch it with a CPU/memory limit.
5. Inspect the running container, its logs, and then stop it.
6. Show the telemetry chart, threshold alerts, explainable anomaly/capacity insights, and audit log.

If Docker or QEMU is unavailable on the demo machine, show the corresponding readiness status honestly; do not present a simulated operation as a real one.
