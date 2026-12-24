"""Reconstruct the task from fixed git blobs or their offline copies."""

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .tasks import Task

TARGET = "src/release.js"
# The task stub is supplied by the lab. Only these five files come from Git.
BASE_FILES = (
    "data/corpus.json",
    "data/expansion.json",
    "src/german.js",
    "src/keyword.js",
    "src/search.js",
)


@dataclass(frozen=True)
class Snapshot:
    source: str
    digest: str
    files: dict[str, str]


def snapshot(task: Task, repo: Path | None = None) -> Snapshot:
    manifest = json.loads((task.folder / "snapshot.json").read_bytes())
    if task.workshop and repo:
        raise ValueError("--repo ist nur für Aufgaben mit Git-Commit verfügbar")
    names = task.spec.targets if task.workshop else [*BASE_FILES, TARGET]
    if manifest["commit"] != task.spec.commit or set(manifest["files"]) != set(names):
        raise ValueError("Snapshot passt nicht zur Aufgabe")
    files = {}
    for name in names:
        if repo is not None and name != TARGET:
            blob = subprocess.run(
                [
                    "git",
                    "--no-replace-objects",
                    "-C",
                    str(repo),
                    "cat-file",
                    "blob",
                    f"{task.spec.commit}:{name}",
                ],
                capture_output=True,
                timeout=15,
                check=False,
            )
            if blob.returncode:
                raise ValueError(f"{name} fehlt in Git-Commit {task.spec.commit}")
            content = blob.stdout
        else:
            content = (task.folder / "fixture" / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != manifest["files"][name]:
            raise ValueError(f"Snapshot-Prüfsumme falsch für {name}")
        files[name] = content.decode("utf-8")
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    return Snapshot("git" if repo else "fixture", digest, files)
