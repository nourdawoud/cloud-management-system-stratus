# Project & Testing Report — Northstar Cloud Management System

## 1. Executive summary

Northstar is a local Cloud Management System designed to demonstrate practical virtualization and container-management workflows using QEMU and Docker. It provides a browser-based control plane and an interactive CLI, plus telemetry, alerting, explainable capacity insights, and an audit trail.

The project directly addresses the course brief's required VM and Docker operations. The UI and monitoring features extend the baseline with an operationally meaningful live demonstration.

## 2. Phase 3 archive audit and remediation

The submitted `cms-phase3.zip` contained 37 ZIP entries, including the Python backend, QEMU/Docker service modules, API blueprints, monitoring logic, and four original test files. The frontend consisted of a 221-byte placeholder page with no CSS or JavaScript assets. The archive did not contain a User Manual or a full Project and Testing Report.

The source review identified these specific gaps and remediations:

| Finding in Phase 3 | Impact | Remediation in this build |
|---|---|---|
| Placeholder-only `templates/index.html`; empty `static/` | No usable user interface | Added complete responsive dashboard, CSS design system, client-side workflows, charts, forms, status/empty/error states |
| Config VM batch validated before creation, but each VM committed separately | A failure during later disk creation could leave a partial batch | Added `create_vms_batch`: validate all entries, provision disks, commit all VM rows together, clean up directories on failure |
| Process liveness checked mainly by PID and process name | PID reuse could confuse VM state | Added QEMU command-line identity check including the VM name before reporting/terminating the process |
| `CMS_DEV_MODE` was described as a missing-runtime fallback but no such fallback existed | Misleading setup/error guidance | Removed the false fallback claim; missing Docker/QEMU dependencies now remain explicit |
| Subprocess gateway did not validate an empty command and left the parent log handle open for spawned processes | Fragile edge cases and resource leak | Added non-empty argument validation, OS error mapping, and context-managed log file handling |
| No full User Manual or Project & Testing Report | Required documentation deliverables absent | Added `docs/USER_MANUAL.md` and this report, plus architecture and demo runbook |
| Existing monitoring insights had limited explanation of their statistical basis | Harder to defend during technical questioning | Added sample/trend basis text for capacity and workload recommendations; documented rules and limitations |

The baseline already contained working implementations for most required Docker service operations and a CLI menu. Those were retained and connected to the new UI rather than replaced without reason.

## 3. Requirements traceability

| ID | Mandatory requirement | Implementation location | Verification method |
|---|---|---|---|
| R1 | Create VM using interactive CPU, memory, disk input | `cms/services/qemu.py`, `cms/api/vms.py`, dashboard VM form, `cli.py` | API/unit test + live `qemu-img`/QEMU test |
| R2 | Create VM from configuration file | `qemu.parse_config`, `create_vms_batch`, upload/API/CLI | YAML/JSON tests + live QEMU test |
| R3 | Create Dockerfile using user-selected path and content | `cms/services/dockerx.py`, `/api/images/dockerfile`, UI/CLI | path validation and file-content test |
| R4 | Build Docker image using Dockerfile and tag | `dockerx.build_image`, `/api/images/build` | mocked command test + live Docker build |
| R5 | List all local Docker images | `dockerx.list_images`, `/api/images` | mocked JSON output + live Docker daemon |
| R6 | List running containers | `dockerx.list_running`, `/api/containers` | mocked JSON output + live Docker daemon |
| R7 | Stop selected container | `dockerx.stop_container`, `/api/containers/<ref>/stop` | command assertion + live container stop |
| R8 | Search local image by name/tag | `dockerx.search_local`, `/api/images/search` | local result filtering test |
| R9 | Search Docker Hub by name | `dockerx.search_hub`, `/api/images/hub-search` | mocked CLI result + live registry connectivity |
| R10 | Pull/download image | `dockerx.pull_image`, `/api/images/pull` | command assertion + live Docker pull |
| D1 | User Manual | `docs/USER_MANUAL.md` | Document review |
| D2 | Project and Testing Report | This document | Document review |

## 4. System design

### 4.1 Technology choices

- **Python + Flask:** small HTTP/API layer with straightforward integration to local command-line runtimes.
- **HTML/CSS/vanilla JavaScript:** no frontend build step; direct control over the visual system and low setup friction for a lab demonstration.
- **SQLite:** local persistent inventory, metric history, alert state, and audit events without requiring a separate database service.
- **QEMU + qemu-img:** VM disk creation and VM process lifecycle. QCOW2 supports compact images and internal snapshots.
- **Docker CLI:** image and container operations using the same command vocabulary students learn in the course.
- **psutil:** host and process telemetry.
- **PyYAML:** configuration-driven VM provisioning.

### 4.2 Architecture

The browser calls Flask API blueprints. Blueprints validate request shape and delegate to service modules. QEMU/Docker service modules validate domain inputs and call the single subprocess gateway. The gateway passes argument arrays, never invokes `shell=True`, and enforces command timeouts. SQLite stores persistent application state. A background sampler records metrics and evaluates rules.

### 4.3 Data and operational flow

VM creation validates all resource parameters, creates a QCOW2 disk, and persists metadata. Config batches are validated before provisioning and commit metadata as a single batch. Dockerfile creation confines paths to the configured workspace. Docker builds use the Dockerfile parent directory as build context. Telemetry samples host, QEMU processes, and Docker containers. Rules create alerts; derived insights explain their underlying sample/trend basis.

## 5. High-value differentiators

### 5.1 Live infrastructure telemetry

The sampler records host CPU, memory, and disk utilization; QEMU process CPU/memory; and Docker container CPU/memory. Historical samples are plotted in the interface.

### 5.2 Alerting with persistence and acknowledgement

Threshold rules use consecutive-sample logic for CPU and cooldown suppression. Alerts are persisted and can be acknowledged, so the demonstration can show an operational lifecycle rather than a transient toast.

### 5.3 Explainable anomaly detection

The anomaly rule uses a z-score against the preceding sample window and a minimum absolute change. The minimum delta prevents small changes in low-variance signals from creating noisy alerts. This is a statistical heuristic, not a trained ML classifier.

### 5.4 Capacity and right-sizing insights

A least-squares trend estimates whether host memory is rising quickly enough to merit attention. Workload mean CPU over a minimum number of samples generates right-sizing or hot-workload hints. The report should present these as decision support, not automatic scaling or guaranteed forecasts.

### 5.5 Auditability

VM, image, container, and alert operations are recorded with timestamp, target, detail, and success state.

## 6. UI/UX design

The interface uses a dark infrastructure-console visual language: restrained teal accent, muted blue secondary series, monospace metadata labels, compact tables, clear status pills, and a left-side domain navigation. The design favors operational density and hierarchy over repeated dashboard cards. Pages cover overview, VMs, containers, image registry, metrics/insights, alerts, and activity. Forms, loading/empty states, success/error toasts, and runtime readiness are included.

## 7. Validation and testing strategy

The test suite is designed at three levels:

1. **Unit tests:** validators, safe path handling, anomaly scoring, regression slope, and resource normalization.
2. **Service/API tests:** mock `core.shell.run` to verify exact QEMU/Docker command construction, request validation, JSON response contracts, rollback behavior, and error handling without requiring host virtualization.
3. **Integration tests:** on a Linux host with Docker daemon and QEMU installed, create/start/stop/delete a small VM; create/build/list/search/pull an image; run/list/log/stop a container; and observe actual telemetry/alerts.

### 7.1 Automated test coverage map

| Test file | Scope |
|---|---|
| `tests/test_core.py` | Name/tag/path validation, integer ranges, shell argument safety, health endpoint |
| `tests/test_phase2.py` | VM create/config/snapshot/clone; Dockerfile/build/image search/Hub search/pull/container stop; audit events |
| `tests/test_monitoring.py` | Threshold streaks, alert acknowledgement, anomaly spike, memory trend, VM crash detection, metrics and SSE |
| `tests/test_required_workflows.py` | Mandatory VM and Docker API workflows, JSON config, duplicate-batch rejection, batch rollback, port validation |

### 7.2 Execution status for this delivered archive

**Automated test execution was not completed in the build environment.** The environment used to assemble this archive did not have Flask installed, and package installation could not reach the package index. An initial pytest invocation therefore stopped during test collection with `ModuleNotFoundError: No module named 'cms'` / missing Flask dependency, before tests could execute. This is an environment/dependency limitation, not a passing test result.

Python syntax compilation and JavaScript syntax checks are recorded separately in the handoff notes. They do not prove runtime behavior. Run the following on the target machine after installing `requirements.txt`:

```bash
python -m pip install -r requirements.txt
pytest -q
```

Do not fill in a passing test count until this command has been run successfully. Capture terminal output and screenshots of live operations for the final submission.

## 8. Integration test plan and evidence checklist

| Test ID | Procedure | Expected evidence |
|---|---|---|
| IT-01 | Create a VM with 2 vCPU, 2 GB RAM, 20 GB disk | VM row and QCOW2 disk in `vms/<name>/` |
| IT-02 | Upload `examples/vms.yaml` | Two VM inventory rows with source `config` |
| IT-03 | Start and stop a VM | Status transition and QEMU process/log |
| IT-04 | Create a Dockerfile and build a tagged image | Build output and `docker images` result |
| IT-05 | Search local image by repository and tag | Filtered local result |
| IT-06 | Search Docker Hub for `nginx` and pull it | Search result and local image listing |
| IT-07 | Run a container with CPU/memory limits | `docker ps` output and UI row |
| IT-08 | Read logs and stop container | Log output and container absent from running list |
| IT-09 | Observe CPU/memory history | Non-empty chart with timestamps |
| IT-10 | Trigger a controlled high-load event and observe alert | Alert record and acknowledgement state |
| IT-11 | Review capacity insight and audit log | Explanation/basis and event history |

## 9. Performance evaluation plan

No measured performance numbers are claimed in this report because the build environment could not install Flask or run the application. On the target demo host, record the following measurements and attach terminal/browser evidence:

| Measurement | How to collect | What to report |
|---|---|---|
| Dashboard/API responsiveness | Browser DevTools Network panel; repeat Overview and inventory requests | Median and 95th-percentile response time, plus host CPU/RAM during the test |
| Telemetry cadence | Compare timestamps in `/api/metrics` with `CMS_METRIC_INTERVAL` | Observed sample interval and any gaps under Docker load |
| Sampler overhead | Compare host CPU/memory with sampler enabled and disabled for the same idle period | Approximate incremental CPU and memory overhead |
| Docker image build duration | Capture start/end timestamps for a known small Dockerfile | Build duration and image size |
| Docker pull duration | Capture start/end timestamps for `nginx:latest` | Pull duration and network conditions |
| VM disk provisioning | Capture `qemu-img create` start/end and resulting QCOW2 file size | Provisioning duration, requested virtual capacity, allocated file size |
| VM start/stop | Capture UI/API timestamps and process state | Startup/shutdown duration and QEMU log outcome |
| Alert response | Trigger bounded demo load and inspect metric/alert timestamps | Number of samples until alert and duplicate suppression behavior |

For repeatability, record host CPU model/core count, RAM, OS/kernel, Docker version, QEMU version, KVM availability, Python version, and network conditions. Use the same host and workload for before/after comparisons.

## 10. Known limitations and risks

- The application is intended for a single local host. It does not implement user login, RBAC, CSRF protection, or multi-tenant isolation.
- Docker daemon access is highly privileged. Do not expose the app to an untrusted network.
- KVM availability depends on host hardware, firmware, kernel modules, and permissions. TCG fallback is slower.
- The VM start command currently targets `qemu-system-x86_64`; other guest architectures need explicit binary/device profiles.
- VM network configuration uses QEMU user networking with a localhost SSH forward; it is not a full virtual network manager.
- Docker Hub search/pull requires network access and a working Docker CLI. Rate limits and registry availability may affect a live demo.
- Anomaly and capacity insights are explainable heuristics. They are not a trained predictive model and do not perform automatic scaling.
- Actual Docker/QEMU integration and performance must be evaluated on the final demonstration machine.

## 11. Conclusion

The system is structured around the mandatory course operations and adds live observability, persistent alerts, explainable statistical insights, and audit history to improve the quality of the technical demonstration. Final acceptance should be based on successful execution of the automated test suite and the live integration checklist on the target Linux machine, with captured evidence attached to the final submission.
