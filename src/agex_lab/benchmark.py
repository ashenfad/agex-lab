"""Pinned SkillEvolBench tasks. Never execute a submission or a grader on the host."""

import io
import json
import re
import subprocess
import tarfile
import tomllib
from pathlib import Path, PurePosixPath

URL = "https://github.com/AIoT-MLSys-Lab/SkillEvolBench.git"
SOURCE = Path(".data/upstream")
ROOT = "/root/task"
PACKAGES = [
    "pytest==8.3.5",
    "pytest-json-report==1.5.0",
    "PyYAML==6.0.2",
    "pandas==2.2.3",
    "tzdata",
]
Tree = dict[str, bytes]


def git(*args):
    return subprocess.check_output(["git", "-C", str(SOURCE), *args], text=True).strip()


def prepare(config):
    if not SOURCE.exists():
        SOURCE.mkdir(parents=True)
        git("init", "-q")
        git("remote", "add", "origin", URL)
    rev = config["revision"]
    if git("status", "--porcelain"):
        raise RuntimeError(f"Dirty benchmark checkout at {SOURCE}")
    if subprocess.run(
        ["git", "-C", str(SOURCE), "cat-file", "-e", rev + "^{commit}"],
        check=False,
        stderr=subprocess.DEVNULL,
    ).returncode:
        git("fetch", "--depth=1", "--filter=blob:none", "origin", rev)
    git(
        "sparse-checkout",
        "set",
        "--cone",
        *["benchmark/tasks/" + name for name in config["tasks"].values()],
    )
    git("checkout", "--detach", rev)
    verify(config)


def verify(config):
    if git("rev-parse", "HEAD") != config["revision"] or git("status", "--porcelain"):
        raise RuntimeError("Expected clean pinned task checkout. Run lab prepare.")
    for key, name in config["tasks"].items():
        root = task_dir(name)
        meta = tomllib.loads((root / "task.toml").read_text())["metadata"]
        if meta["task_id"] != key:
            raise ValueError(f"Task mismatch at {root}")


def task_dir(name):
    return SOURCE / "benchmark/tasks" / name


def read_tree(directory: Path) -> Tree:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def starter(task: Path) -> Tree:
    tree = read_tree(task / "environment")
    del tree["Dockerfile"]
    if "README.md" in tree:
        tree["README.md"] = re.sub(
            rb"(?m)^# .*E\d+-LS\d+.*$", b"# Project", tree["README.md"]
        )
    return tree


def localize(tree: Tree) -> Tree:
    """Give Sandtrap script entrypoints their normal location and resolve dataclass annotations eagerly."""
    tree = tree.copy()
    for name, body in tree.items():
        if not name.endswith(".py"):
            continue
        if name == "mock_api.py":
            body = body.replace(b"from __future__ import annotations", b"")
        if b"__file__" in body:
            lines = body.splitlines(keepends=True)
            index = next(i for i, line in enumerate(lines) if b"__file__" in line)
            lines.insert(
                index,
                f"try:\n    __file__\nexcept NameError:\n    __file__ = {ROOT + '/' + name!r}\n".encode(),
            )
            body = b"".join(lines)
        tree[name] = body
    return tree


def instruction(task):
    prompt = (task / "instruction.md").read_text()
    prompt = re.sub(r"(?m)^# E4-LS5-T\d+ — ", "# ", prompt)
    return re.sub(r"(?m)^# E6-LS4: .*", "# Task", prompt)


def archive(tree: Tree) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as out:
        for name, body in tree.items():
            if (
                not name
                or PurePosixPath(name).is_absolute()
                or ".." in PurePosixPath(name).parts
            ):
                raise ValueError(f"Unsafe filename {name!r}")
            info = tarfile.TarInfo(name)
            info.size = len(body)
            out.addfile(info, io.BytesIO(body))
    return buf.getvalue()


def unpack(data: bytes) -> Tree:
    with tarfile.open(fileobj=io.BytesIO(data)) as src:
        return {m.name: src.extractfile(m).read() for m in src if m.isfile()}


def grade(task: Path, submission: Tree, *, reference=False, backend="docker"):
    files = {f"task/{name}": body for name, body in submission.items()}
    files.update(
        {f"tests/{name}": body for name, body in read_tree(task / "tests").items()}
    )
    files["instruction.md"] = (task / "instruction.md").read_bytes()
    # The offline VM already has the grader's exact requirements.
    script = files["tests/test.sh"].decode()
    lines = script.splitlines(True)
    files["tests/test.sh"] = "".join(
        line for line in lines if not line.startswith('"$PYTHON_BIN" -m pip install ')
    ).encode()
    command = "set -eu\nexport PROJECT_ROOT=/root/task HARBOR_LOG_DIR=/root/score PYTHONDONTWRITEBYTECODE=1\n"
    if reference:
        files["solution/solve.sh"] = (task / "solution/solve.sh").read_bytes()
        command += "bash /root/solution/solve.sh\n"
    command += "cd /root/task\nbash /root/tests/test.sh"
    if backend == "docker":
        code, logs, transcript = docker_grade(files, command)
    elif backend == "dud":
        import dud

        with dud.session(
            "vm", workspace="/root", packages=PACKAGES, memory_mib=1024
        ) as guest:
            guest.push_tree(archive(files))
            result = guest.shell(command, timeout=120)
            code, logs, transcript = (
                result.exit_code,
                guest.diff().writes,
                result.transcript,
            )
    else:
        raise ValueError(f"Unknown grader {backend}")
    if code not in (0, 1) or "score/reward.txt" not in logs:
        raise RuntimeError(f"Verifier exit {code}: {transcript[-1000:]}")
    return parse_score(code, logs)


def parse_score(code, logs):
    score = json.loads(logs["score/score_report.json"])
    groups = {
        d["name"]: [d["tests_passed"], d["tests_matched"]] for d in score["dimensions"]
    }
    if not all(
        any(k.startswith(group) and total for k, (_, total) in groups.items())
        for group in ("outcome", "process")
    ):
        raise RuntimeError(f"Missing checks: {groups}")
    reward = float(logs["score/reward.txt"])
    if not 0 <= reward <= 1:
        raise ValueError("Invalid reward")
    return {"reward": reward, "passed": reward >= 1 and code == 0, "checks": groups}


IMAGE = "agex-lab-verifier:1"


def build_docker():
    dockerfile = (
        "FROM python:3.12-slim\nRUN python -m pip install --no-cache-dir "
        + " ".join(PACKAGES)
        + "\n"
    )
    subprocess.run(
        ["docker", "build", "-t", IMAGE, "-"], input=dockerfile.encode(), check=True
    )


def docker_grade(files, command):
    # No host mounts. Feed regular files over stdin, return only the two reports.
    script = (
        """set -eu
cd /root
tar xf -
set +e
(
"""
        + command
        + """
) >&2
code=$?
set -e
if [ -f score/reward.txt ] && [ -f score/score_report.json ]; then
    tar cf - score/reward.txt score/score_report.json
fi
exit "$code"
"""
    )
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network=none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,size=256m",
            "--tmpfs",
            "/root:rw,size=128m",
            "--memory=1g",
            "--pids-limit=128",
            "--cpus=1",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            IMAGE,
            "timeout",
            "120",
            "bash",
            "-c",
            script,
        ],
        input=archive(files),
        check=False,
        capture_output=True,
        timeout=150,
    )
    return (
        result.returncode,
        unpack(result.stdout) if result.stdout else {},
        result.stderr.decode(errors="replace"),
    )
