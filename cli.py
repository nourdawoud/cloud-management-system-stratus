"""Interactive terminal front-end covering every mandatory feature (course requirement path)."""
from cms import db
from cms.config import Config
from cms.core.errors import CMSError
from cms.services import dockerx as d
from cms.services import qemu

con = db.connect(Config.DB_PATH)


def ask(p, default=None):
    s = input(f"{p}{f' [{default}]' if default is not None else ''}: ").strip()
    return s or default


def table(rows, cols):
    if not rows:
        return print("  (none)")
    w = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    print("  " + "  ".join(c.upper().ljust(w[c]) for c in cols))
    for r in rows:
        print("  " + "  ".join(str(r[c]).ljust(w[c]) for c in cols))


def vm_interactive():
    spec = {"name": ask("VM name"), "vcpus": ask("vCPUs", 2), "memory_mb": ask("Memory MB", 1024),
            "disk_gb": ask("Disk GB", 10), "iso": ask("ISO path (optional)")}
    print("Created:", qemu.create_vm(con, Config, spec, "interactive")["name"])


def vm_config():
    with open(ask("Path to YAML config file")) as f:
        specs = qemu.parse_config(f.read())
    for s in specs:
        qemu.normalize(s, Config)
    print("Created:", ", ".join(qemu.create_vm(con, Config, s, "config")["name"] for s in specs))


def mk_dockerfile():
    path = ask("Save path (relative to dockerfiles/)", "app/Dockerfile")
    print("Enter Dockerfile contents, finish with a line containing only END:")
    lines = []
    while (l := input()) != "END":
        lines.append(l)
    print("Saved:", d.create_dockerfile(Config.DOCKERFILE_ROOT, path, "\n".join(lines))["path"])


MENU = [
    ("Create VM (interactive)", vm_interactive),
    ("Create VM (config file)", vm_config),
    ("List VMs", lambda: table(qemu.list_vms(con), ["name", "vcpus", "memory_mb", "disk_gb", "status"])),
    ("Start VM", lambda: print(qemu.start_vm(con, Config, ask("VM name"))["status"])),
    ("Stop VM", lambda: print(qemu.stop_vm(con, ask("VM name"))["status"])),
    ("Create Dockerfile", mk_dockerfile),
    ("Build image", lambda: print(d.build_image(Config.DOCKERFILE_ROOT, ask("Dockerfile path"), ask("Image name:tag"))["tag"], "built")),
    ("List images", lambda: table(d.list_images(), ["repository", "tag", "id", "size"])),
    ("List running containers", lambda: table(d.list_running(), ["id", "name", "image", "status"])),
    ("Stop a container", lambda: print("Stopped", d.stop_container(ask("Container name/ID"))["stopped"])),
    ("Search local images", lambda: table(d.search_local(ask("Name or name:tag")), ["repository", "tag", "id", "size"])),
    ("Search DockerHub", lambda: table(d.search_hub(ask("Image name")), ["name", "stars", "official", "description"])),
    ("Pull image from DockerHub", lambda: print("Pulled", d.pull_image(ask("Image name:tag"))["image"])),
]

if __name__ == "__main__":
    while True:
        print("\nCloud Management System")
        for i, (label, _) in enumerate(MENU, 1):
            print(f" {i:>2}. {label}")
        print("  0. Exit")
        c = ask("Choose")
        if c == "0":
            break
        try:
            MENU[int(c) - 1][1]()
        except (ValueError, IndexError):
            print("Invalid choice")
        except CMSError as e:
            print(f"Error: {e.message}" + (f"\n  Hint: {e.hint}" if e.hint else ""))
        except (KeyboardInterrupt, EOFError):
            break
