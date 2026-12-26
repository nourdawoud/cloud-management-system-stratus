# UGRF / Technical Discussion Demo Runbook

## Pre-demo checklist

- Use an Ubuntu/Linux machine with Docker Engine, `qemu-system-x86_64`, and `qemu-img` installed.
- Verify `docker info`, `qemu-system-x86_64 --version`, and `qemu-img --version` before presenting.
- Ensure KVM is available (`ls -l /dev/kvm`) or prepare to explain TCG software fallback.
- Install Python dependencies and run `pytest -q`.
- Start the application on loopback and open the dashboard.
- Prepare an installer ISO only if you plan to boot a guest OS; otherwise demonstrate VM disk provisioning and explain that creation and guest installation are separate steps.
- Pull `nginx:latest` ahead of time if the venue network is unreliable.

## Suggested 8–10 minute sequence

1. **Overview (1 min):** explain control plane, service readiness, and real host metrics.
2. **VM provisioning (2 min):** create a VM interactively; upload `examples/vms.yaml`; show inventory and disk files. Start/stop a VM if hardware and time permit.
3. **Image lifecycle (2 min):** create a Dockerfile, build a tagged image, list and search local images, search Docker Hub, pull nginx.
4. **Container lifecycle (1–2 min):** run nginx with CPU/memory constraints, inspect logs, stop it.
5. **Observability (2 min):** select **Run bounded load demo** to start the one-CPU/64 MB Alpine workload, wait for container telemetry and the CPU threshold alert, then select **Stop demo**. Show the alert lifecycle, anomaly/forecast basis, and audit events.
6. **Close (30 sec):** summarize mandatory coverage, differentiators, and known operating boundaries.

## Technical questions to prepare for

- **Why QEMU and QCOW2?** QEMU is the system emulator/hypervisor interface; qemu-img provisions QCOW2 disks, which support snapshots and backing files.
- **What is KVM?** Linux kernel virtualization acceleration; if unavailable, QEMU can use TCG emulation at lower performance.
- **How is command injection prevented?** Validated inputs, path confinement, and subprocess argument arrays without `shell=True`.
- **How does the anomaly detector work?** It compares the latest metric with a recent baseline using a z-score and minimum absolute delta; it is explainable statistical detection, not ML.
- **How are alerts prevented from spamming?** Consecutive-sample thresholds and a cooldown keyed by scope/reference/message.
- **What is not production-ready?** Authentication/RBAC, multi-tenant isolation, full virtual networking, distributed database, and hardened operations.
