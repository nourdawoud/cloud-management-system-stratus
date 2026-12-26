"""Central configuration. Override with environment variables (CMS_*)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    DB_PATH = Path(os.getenv("CMS_DB", BASE_DIR / "data" / "cms.db"))
    VM_DIR = Path(os.getenv("CMS_VM_DIR", BASE_DIR / "vms"))
    DOCKERFILE_ROOT = Path(os.getenv("CMS_DOCKERFILE_ROOT", BASE_DIR / "dockerfiles"))
    QEMU_BIN = os.getenv("CMS_QEMU", "qemu-system-x86_64")
    QEMU_IMG = os.getenv("CMS_QEMU_IMG", "qemu-img")
    METRIC_INTERVAL_S = int(os.getenv("CMS_METRIC_INTERVAL", "2"))
    METRIC_RETENTION_S = int(os.getenv("CMS_METRIC_RETENTION", "3600"))
    CMD_TIMEOUT_S = int(os.getenv("CMS_CMD_TIMEOUT", "30"))
    # Limits enforced on VM creation (validated server-side)
    MAX_VCPUS = 16
    MAX_MEMORY_MB = 32768
    MAX_DISK_GB = 500
    START_SAMPLER = os.getenv("CMS_SAMPLER", "1") == "1"
    CPU_ALERT_PCT = 85
    MEM_ALERT_PCT = 90
    DISK_ALERT_PCT = 90
    ALERT_STREAK = 3          # consecutive samples above threshold before alerting
    ALERT_COOLDOWN_S = 120    # suppress duplicate alerts
    CONTAINER_EVERY_N = 2     # docker stats is slow; sample every N ticks
