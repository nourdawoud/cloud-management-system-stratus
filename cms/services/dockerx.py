"""Docker operations via the docker CLI through the safe shell gateway."""
import json

from ..core import shell
from ..core import validators as v
from ..core.errors import BackendUnavailable, CommandFailed, Conflict, ValidationError

MAX_DOCKERFILE = 64 * 1024


def _docker(args, timeout=30):
    try:
        return shell.run(["docker", *args], timeout=timeout)
    except CommandFailed as e:
        if "daemon" in e.message.lower() and "connect" in e.message.lower():
            raise BackendUnavailable("Docker daemon is not reachable",
                                     hint="Start Docker (sudo systemctl start docker) and ensure your user is in the docker group.")
        raise


def _jlines(out):
    return [json.loads(x) for x in out.splitlines() if x.strip()]


# 1 / create Dockerfile
def create_dockerfile(root, user_path, content, overwrite=False):
    if not isinstance(content, str) or not content.strip():
        raise ValidationError("Dockerfile content is empty")
    if len(content.encode()) > MAX_DOCKERFILE:
        raise ValidationError("Dockerfile too large (max 64 KB)")
    import re
    if not any(re.match(r"^FROM\s+", line.strip(), re.IGNORECASE) for line in content.splitlines()):
        raise ValidationError("A Dockerfile must contain a FROM instruction")
    path = v.safe_path(user_path or "Dockerfile", root)
    if path.exists() and path.is_dir():
        path = path / "Dockerfile"
    if path.exists() and not overwrite:
        raise Conflict(f"{path} already exists", hint="Enable overwrite to replace it")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if content.endswith("\n") else content + "\n")
    return {"path": str(path), "bytes": path.stat().st_size}


# 2 / build image
def build_image(root, dockerfile_path, tag):
    tag = v.image_ref(tag)
    path = v.safe_path(dockerfile_path, root)
    if not path.is_file():
        raise ValidationError(f"Dockerfile not found: {path}")
    r = _docker(["build", "-f", str(path), "-t", tag, str(path.parent)], timeout=900)
    return {"tag": tag, "log_tail": (r.stdout + r.stderr).strip().splitlines()[-15:]}


# 3 / list images
def list_images():
    out = _docker(["images", "--format", "{{json .}}"]).stdout
    return [{"repository": i["Repository"], "tag": i["Tag"], "id": i["ID"],
             "size": i["Size"], "created": i["CreatedSince"]} for i in _jlines(out)]


# 6 / search local images
def search_local(term):
    t = v.search_term(term).lower()
    name, _, tag = t.partition(":")
    return [i for i in list_images()
            if name in i["repository"].lower() and (not tag or tag in i["tag"].lower())]


# 7 / search DockerHub
def search_hub(term, limit=25):
    t = v.search_term(term)
    limit = v.int_range(limit, "limit", 1, 50)
    out = _docker(["search", "--limit", str(limit), "--format", "{{json .}}", t], timeout=40).stdout
    return [{"name": i["Name"], "description": i["Description"],
             "stars": int(i["StarCount"] or 0), "official": str(i["IsOfficial"]).lower() in ("true", "[ok]")}
            for i in _jlines(out)]


# 8 / pull
def pull_image(ref):
    ref = v.image_ref(ref)
    r = _docker(["pull", ref], timeout=900)
    return {"image": ref, "log_tail": r.stdout.strip().splitlines()[-5:]}


# 4 / running containers
def list_running():
    out = _docker(["ps", "--format", "{{json .}}"]).stdout
    return [{"id": c["ID"], "name": c["Names"], "image": c["Image"], "status": c["Status"],
             "ports": c["Ports"], "running_for": c["RunningFor"]} for c in _jlines(out)]


# 5 / stop
def stop_container(ref):
    ref = v.container_ref(ref)
    _docker(["stop", "-t", "10", ref], timeout=40)
    return {"stopped": ref}


# extras: run with limits, logs, live stats
def run_container(image, name=None, cpus=None, memory=None, ports=(), command=None):
    args = ["run", "-d", "--restart", "no"]
    if name:
        args += ["--name", v.container_ref(name)]
    if cpus:
        args += ["--cpus", v.cpus(cpus)]
    if memory:
        args += ["--memory", v.mem_limit(memory)]
    if not isinstance(ports, (list, tuple)):
        raise ValidationError("ports must be a list of host:container mappings")
    for p in ports:
        args += ["-p", v.port_map(p)]
    args.append(v.image_ref(image))
    if command:  # internal use only (demo load generator); never exposed to user input
        args += list(command)
    return {"id": _docker(args, timeout=60).stdout.strip()[:12]}


def logs(ref, tail=200):
    r = _docker(["logs", "--tail", str(v.int_range(tail, "tail", 1, 2000)), v.container_ref(ref)])
    return (r.stdout + r.stderr).splitlines()


def stats():
    out = _docker(["stats", "--no-stream", "--format", "{{json .}}"], timeout=20).stdout
    return _jlines(out)
