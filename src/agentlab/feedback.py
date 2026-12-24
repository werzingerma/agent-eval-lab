"""Paired feedback experiment. Every revision starts from the same chat."""

import hashlib
import json
from enum import StrEnum
from pathlib import Path

from .benchmark import usage
from .coding import Strategy, generate
from .grading import Cases
from .ollama import OPTIONS, TokenLimit
from .runner import evaluate
from .sandbox import Runtime
from .snapshot import snapshot
from .workshop import display, score


class Feedback(StrEnum):
    BASIC = "basic"
    VALUES = "values"
    RULE = "rule"
    EXAMPLES = "examples"
    DIAGNOSIS = "diagnosis"


# First probe = published prompt example. Extra inputs never become scoring cases.
PROBES = {
    "page": (
        "A full final page does not create another page.",
        ([0, 4], 0, "Zero results require zero pages."),
        ([9, 4], 3, "A partial final page counts as one page."),
    ),
    "format": (
        "Export slug without a URL prefix.",
        (
            ["anchor", " ML Basics "],
            "#ml-basics",
            "Keep anchor as a named export with its # prefix.",
        ),
        (
            ["path", " My  Notes "],
            "/wiki/my--notes",
            "Keep the path export, /wiki/ prefix and each space.",
        ),
    ),
    "merge": (
        "Intervals touching at an endpoint stay separate.",
        (
            [[[6, 8], [1, 7]]],
            [[1, 8]],
            "Sort before merging overlaps and preserve the original input.",
        ),
        ([[[2, 9], [4, 6], [9, 9]]], [[2, 9]], "Ignore empty ranges and preserve the outer range."),
    ),
    "tags": (
        "Trim and deduplicate case-insensitively while retaining the first spelling.",
        (
            [["  ", " Python ", "PYTHON"]],
            ["Python"],
            "Skip blank tags and keep the first trimmed spelling.",
        ),
        (
            [["Dev Ops", " Go", "go"]],
            ["Dev Ops", "Go"],
            "Preserve tag order and internal whitespace.",
        ),
    ),
    "filters": (
        "Use one URLSearchParams tag entry per value and escape plus signs.",
        (
            ["decode", "tag=X&lang=en&tag=X"],
            ["X", "X"],
            "Read all tag values in order, ignoring other keys.",
        ),
        (
            ["encode", ["x y", "a,b"]],
            "tag=x+y&tag=a%2Cb",
            "Use URLSearchParams escaping for spaces and commas.",
        ),
    ),
    "lookup": (
        "Keep repeated IDs and read at most rows.length array elements in total.",
        (
            [[{"id": 7, "title": "Red"}, {"id": 7, "title": "Blue"}], [7]],
            {"values": ["Red"], "withinBudget": True},
            "The first row wins for duplicate IDs.",
        ),
        (
            [[{"id": 4, "title": "X"}], [3, 4]],
            {"values": [None, "X"], "withinBudget": True},
            "Keep null at each missing ID and respect the read budget.",
        ),
    ),
    "tests": (
        "Return false when take ignores the limit, including when a check fails.",
        (
            ["prefix"],
            True,
            "Accept a correct implementation that copies the first min(limit, length) elements.",
        ),
        (["suffix"], False, "Reject an implementation returning the last limit elements."),
    ),
}


def public_cases(task, cases):
    rule, second, third = PROBES[task.worker_options["exercise"]]
    first = cases.contract[0]
    probes = [(first["input"], first["expected"], rule), second, third]
    hidden = [c["input"] for c in cases.contract[1:] + cases.regression]
    if any(args in hidden for args, _, _ in probes):
        raise ValueError("Öffentliches Beispiel überschneidet sich mit der Schlussprüfung")
    return probes


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def inspect_draft(backend, task, files, probes):
    def execute(stage, **inputs):
        return backend.execute(
            {"stage": stage, "files": files, **task.worker_options, **inputs},
            task.spec.limits,
            task.spec.timeout_seconds,
        )["result"]

    issues = execute("diagnose")["issues"]
    results = []
    for args, expected, rule in probes:
        result = execute("evaluate", contract=[args], regression=[])
        error = result.get("candidateError")
        actual = result["contract"][0] if error is None else None
        results.append(
            {
                "input": args,
                "expected": expected,
                "actual": actual,
                "rule": rule,
                "error": error,
                "passed": error is None and encoded(actual) == encoded(expected),
            }
        )
    return results, issues


def diagnosis(case, issues):
    if issues:
        return "Static check: " + " ".join(i["detail"] for i in issues)[:450]
    actual, expected = case["actual"], case["expected"]
    if case["error"] is not None:
        return "Execution threw before returning the required value. Check the return contract."
    if actual == {"error": "Input changed"}:
        return "The caller's input changed during execution."
    if type(actual) != type(expected):
        return "Returned a different JSON type than expected."
    if isinstance(actual, dict) and actual.get("withinBudget") is False:
        return "Too many indexed reads of rows. Check repeated scans."
    if isinstance(actual, (str, list)):
        index = next(
            (i for i, (a, b) in enumerate(zip(actual, expected, strict=False)) if a != b),
            min(len(actual), len(expected)),
        )
        return f"First mismatch at zero-based position {index}. Expected length {len(expected)}, actual length {len(actual)}."
    if type(actual) is int:
        return f"Numeric result differs from the target by {actual - expected:+d}."
    if type(actual) is bool:
        return (
            "The verifier "
            + ("accepted an incorrect" if actual else "rejected a correct")
            + " implementation."
        )
    return "Check the returned values against the requested order."


def message(mode, results, issues):
    first = next(r for r in results if not r["passed"])

    def detail(r):
        actual = (
            "threw " + r["error"][:300] if r["error"] is not None else encoded(r["actual"])[:300]
        )
        args = encoded(r["input"])
        if r["input"] == ["unlimited"]:
            args = "verify(ids => ids.slice())"
        elif r["input"] == ["prefix"]:
            args = "verify(take that copies the first min(limit, length) elements)"
        elif r["input"] == ["suffix"]:
            args = "verify(take that copies the last min(limit, length) elements)"
        elif isinstance(r["expected"], dict):
            args += " (values = returned array, withinBudget = read limit respected)"
        return f"Input {args}, expected {encoded(r['expected'])}, got {actual}."

    body = "A public test failed."
    if mode == Feedback.EXAMPLES:
        body += "\n" + "\n".join(detail(r) for r in results)
    elif mode != Feedback.BASIC:
        body += "\n" + detail(first)
        if mode == Feedback.RULE:
            body += "\nRequirement: " + first["rule"]
        elif mode == Feedback.DIAGNOSIS:
            body += "\nDiagnostic: " + diagnosis(first, issues)
    return body + "\nFix the module."


def experiment(backend, task, model, output: Path):
    if backend.runtime != Runtime.DOCKER or not task.workshop:
        raise ValueError("Feedback-Vergleich erfordert Workshop-Aufgaben in Docker")
    source = snapshot(task)
    cases = Cases.load(task)
    probes = public_cases(task, cases)
    folder = output / task.spec.id
    folder.mkdir()
    history = []
    drafts = {}

    def write(label, feedback=None):
        trace = folder / f"{label}.jsonl"
        try:
            files = generate(
                model,
                backend,
                task,
                source,
                trace,
                Strategy.DIRECT,
                conversation=history,
                feedback=feedback,
            )
            key = digest(files)
            drafts[key] = files
            (folder / f"{key}.json").write_text(encoded(files), encoding="utf-8", newline="\n")
        except TokenLimit:
            key = None
        stats = usage(trace)
        return {
            "draft": key,
            "input_tokens": stats["input_tokens"],
            "output_tokens": stats["output_tokens"],
        }

    initial = write("initial")
    row = {
        "task": task.spec.id,
        "snapshot": source.digest,
        "prompt_sha256": hashlib.sha256(task.prompt.encode()).hexdigest(),
        "checks_sha256": digest([cases.contract, cases.regression]),
        "public_sha256": digest(probes),
        "initial": initial,
        "branches": {},
    }
    if not initial["draft"]:
        initial["score"] = {"outcome": "limit"}
        row["status"] = "limit"
        return row

    results, issues = inspect_draft(backend, task, drafts[initial["draft"]], probes)
    row["public"] = results
    row["issues"] = issues
    row["history_sha256"] = digest(history)
    row["status"] = "revise" if any(not r["passed"] for r in results) else "pass"
    if row["status"] == "revise":
        for mode in Feedback:
            text = message(mode, results, issues)
            branch = write(mode.value, text)
            row["branches"][mode.value] = {**branch, "feedback": text}
    # The final suite is run only after all chats finish, once per unique submission.
    scores = {
        key: score(evaluate(backend, task, files, cases, task.spec.timeout_seconds, None))
        for key, files in drafts.items()
    }
    for submission in [initial, *row["branches"].values()]:
        submission["score"] = scores.get(submission["draft"], {"outcome": "limit"})
    return row


def run_lab(backend, tasks, model, output):
    output.mkdir(parents=True)
    data = {
        "schema": 1,
        "model": model.name,
        "digest": model.digest,
        "options": OPTIONS,
        "seconds": model.seconds,
        "image": backend.image,
        "tasks": [],
    }
    lines = [
        "# Feedback · " + model.name,
        "",
        "| Aufgabe | Erstentwurf | " + " | ".join(Feedback) + " |",
        "| --- |" + " ---: |" * (1 + len(Feedback)),
    ]
    for task in tasks:
        print(task.spec.id, flush=True)
        row = experiment(backend, task, model, output)
        data["tasks"].append(row)
        cells = [display(row["initial"]["score"])]
        cells.extend(
            display(row["branches"][mode]["score"]) if row["branches"] else "–" for mode in Feedback
        )
        lines.append("| " + task.spec.id + " | " + " | ".join(cells) + " |")
        (output / "feedback.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (output / "feedback.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data
