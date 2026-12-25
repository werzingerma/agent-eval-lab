"""Check archived patches using Git. Only Docker evaluates the resulting modules."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from agentlab.edits import check, guard, inject, load_edits
from agentlab.feedback import digest, inspect_draft, public_cases
from agentlab.grading import Cases
from agentlab.runner import evaluate
from agentlab.sandbox import Backend, Runtime, resolve_image
from agentlab.tasks import discover
from agentlab.workshop import score

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "experiments/edit-scope"


def apply_git(files, path, patch):
    if not patch:
        return None
    with TemporaryDirectory() as work:
        target = Path(work) / path
        target.parent.mkdir()
        target.write_text(files[path], encoding="utf-8", newline="\n")
        args = ["git", "apply", "--include=" + path]
        options = {"input": patch.encode(), "cwd": work, "capture_output": True, "timeout": 10}
        if subprocess.run([*args, "--check", "-"], check=False, **options).returncode:
            return None
        subprocess.run([*args, "-"], check=True, **options)
        if target.is_symlink() or not target.is_file():
            raise ValueError("Keine reguläre Zieldatei")
        return {**files, path: target.read_text(encoding="utf-8")}


def git_results(backend):
    spec, reference = load_edits(ROOT)
    rows = []
    for item in json.loads((ARCHIVE / "diffs.json").read_bytes()):
        name = item["task"]
        base = inject(spec, reference, name)
        changed = apply_git(base, spec[name]["file"], item["patch"])
        row = {"model": item["model"], "task": name, "applied": changed is not None}
        if changed is not None:
            row["changed"] = changed != base
            row["failed"] = check(backend, changed, spec, "public") + check(
                backend, changed, spec, "hidden"
            )
        rows.append(row)
    return rows


def filter_results(backend):
    archive = json.loads((ARCHIVE / "filters.json").read_bytes())
    old = json.loads((ROOT / "experiments/feedback/comparison.json").read_bytes())
    row = next(
        r for r in old["rows"] if r["model"] == "qwen2.5:3b" and r["task"] == "workshop-filters"
    )
    task = next(t for t in discover(ROOT) if t.spec.id == row["task"])
    cases = Cases.load(task)
    probes = public_cases(task, cases)
    start = row["initial"]["draft"]
    public = {}
    for key, files in archive.items():
        if digest(files) != key:
            raise ValueError("Abweichende Prüfsumme")
        results, _ = inspect_draft(backend, task, files, probes)
        public[key] = [i for i, r in enumerate(results) if not r["passed"]]
    decisions = {
        mode: guard({"state": "applied", "draft": branch["draft"]}, start, public)
        for mode, branch in row["branches"].items()
    }

    def grade(files):
        return score(evaluate(backend, task, files, cases, 30, None))

    grades = {key: grade(files) for key, files in archive.items()}
    for entry in [row["initial"], *row["branches"].values()]:
        if grades[entry["draft"]] != entry["score"]:
            raise ValueError("Abweichendes Ergebnis beim Nachspielen des Feedback-Experiments")
    results = {}
    for mode, decision in decisions.items():
        key = row["branches"][mode]["draft"]
        scoped = {**archive[start], "src/encode.js": archive[key]["src/encode.js"]}
        results[mode] = {
            "full": grades[key]["passed"],
            "file": grade(scoped)["passed"],
            "rollback": grades[decision["draft"]]["passed"],
            "state": decision["state"],
        }
    return results


if __name__ == "__main__":
    backend = Backend(ROOT, Runtime.DOCKER, resolve_image())
    data = {"git": git_results(backend), "filters": filter_results(backend)}
    saved = ARCHIVE / "replay.json"
    if saved.is_file() and json.loads(saved.read_bytes()) != data:
        raise ValueError("Archivierter Vergleich weicht ab")
    print(json.dumps(data, ensure_ascii=False))
