# Stratus — Cloud Management System

**Nile University · Cloud Computing Course Project · Version 1.0.0**

Stratus is a local cloud management control plane for QEMU virtual machines and Docker workloads, with a web dashboard, interactive CLI, JSON REST API, telemetry, alerts, capacity insights, and an audit log.

## Documentation

- [Official technical documentation (Markdown)](DOCUMENTATION.md)
- [Official technical documentation (PDF)](Stratus_CMS_Documentation.pdf)
- [Project presentation](Stratus%20%E2%80%94%20Cloud%20Management%20System.pptx)

## Source code

The complete source package is provided as [stratus-cloud-management-system.zip](stratus-cloud-management-system.zip).

## Stack

Python 3.12 · Flask 3 · SQLite (WAL) · QEMU · Docker Engine · psutil · PyYAML · Vanilla HTML/CSS/JavaScript.

## Quick start

From the extracted project directory:

```bash
cd cms
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000. Docker and QEMU must be installed separately for their respective workflows.

## Testing

The supplied documentation reports 46 automated tests passing. Run `python -m pytest -v` from the `cms/` directory to verify the current checkout.

## Security

Stratus is intended for single-host laboratory and demonstration use. It binds to `127.0.0.1:5000` by default and does not provide authentication, RBAC, CSRF protection, or TLS. Do not expose it to an untrusted network.

## Team

- Omar Elnabwy — Frontend & Dashboard
- Yousif Adly — Core Backend
- Omar Abdellhameed — Virtual Machine Management
- Abdalla Hassanien — Docker Image Management
- Nour Hassan — Docker Container Management
- Islam Mahmoud — Monitoring & Analytics

**Naming note:** Some legacy files retain the earlier project name Northstar; they refer to the same codebase and API.
