"""Paired maintenance tasks with constrained edits and a public regression gate."""

import json
import re
import time
from pathlib import Path

from .coding import SYSTEM
from .feedback import digest, encoded
from .ollama import OPTIONS, TokenLimit
from .sandbox import Runtime
from .tasks import Limits

LIMITS = Limits(cpus=1.0, memory_mb=256, pids=64)
MODES = ("full", "function", "diff", "file", "rollback")


def load_edits(root: Path):
    folder = root / "tasks/edits"
    spec = json.loads((folder / "cases.json").read_bytes())
    files = {p: (folder / p).read_text(encoding="utf-8") for p in ("src/links.js", "src/search.js")}
    return spec, files


def inject(spec, files, name):
    task = spec[name]
    path = task["file"]
    if files[path].count(task["original"]) != 1:
        raise ValueError(f"Unklare Fehlerstelle für {name}")
    return {**files, path: files[path].replace(task["original"], task["bug"])}


def patch_file(source, path, patch):
    """Apply a single unified diff to a string. Never resolve a model-supplied path."""
    lines = patch.splitlines()
    if lines[:1] == [f"diff --git a/{path} b/{path}"]:
        lines.pop(0)
        if lines and lines[0].startswith("index "):
            lines.pop(0)
    if lines[:2] != [f"--- a/{path}", f"+++ b/{path}"] or len(lines) < 3:
        raise ValueError("header")
    original = source.splitlines()
    output = []
    cursor = 0
    i = 2
    while i < len(lines):
        match = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?", lines[i])
        if not match:
            raise ValueError("hunk")
        old, n, new, m = [int(v) if v is not None else 1 for v in match.groups()]
        offset = old - int(n > 0)
        if not cursor <= offset <= len(original):
            raise ValueError("offset")
        output.extend(original[cursor:offset])
        cursor = offset
        start = len(output)
        if new - int(m > 0) != start:
            raise ValueError("offset")
        i += 1
        while i < len(lines) and not lines[i].startswith("@@ "):
            line = lines[i]
            if not line or line[0] not in " +-":
                raise ValueError("line")
            if line[0] != "+":
                if cursor >= len(original) or original[cursor] != line[1:]:
                    raise ValueError("context")
                cursor += 1
            if line[0] != "-":
                output.append(line[1:])
            i += 1
        if cursor - offset != n or len(output) - start != m:
            raise ValueError("counts")
    output.extend(original[cursor:])
    return "".join(line + "\n" for line in output)


def check(backend, files, spec, group):
    ids, inputs, expected = [], [], []
    for name, item in spec.items():
        cases = [item["public"]] if group == "public" else item["hidden"]
        for i, (args, value) in enumerate(cases):
            ids.append(f"{name}/{group}/{i}")
            inputs.append([item["file"], name, args])
            expected.append(value)
    actual = backend.execute(
        {"stage": "evaluate", "exercise": "edits", "files": files, "inputs": inputs}, LIMITS, 30
    )["result"]
    if not isinstance(actual, list) or len(actual) != len(ids):
        raise ValueError("Unvollständige Prüfergebnisse")
    return [
        key
        for key, want, got in zip(ids, expected, actual, strict=True)
        if encoded({"value": want}) != encoded(got)
    ]


def ask(model, history, instruction, stats):
    messages = [*history, {"role": "user", "content": instruction}]
    try:
        answer, usage = model.chat(messages, None, model.seconds)
    except TokenLimit as exc:
        stats.append(exc.usage)
        raise
    stats.append(usage)
    code = answer["content"].strip()
    if code.startswith("```diff\n") and code.endswith("```"):
        code = code[8:-3].rstrip()
    if not code or len(code.encode()) > 65536:
        raise ValueError("Leere oder übergroße Antwort")
    return code + "\n", [*messages, {"role": "assistant", "content": code}]


def run_task(backend, model, spec, reference, name, output):
    if backend.runtime != Runtime.DOCKER:
        raise ValueError("Modellcode darf nur in Docker laufen")
    files = inject(spec, reference, name)
    task = spec[name]
    path = task["file"]
    other = next(p for p in files if p != path)
    args, want = task["public"]
    initial = check(backend, files, spec, "public")
    if initial != [f"{name}/public/0"]:
        raise ValueError("Ausgangsfehler stimmt nicht mit der Aufgabe überein")
    prompt = (
        f"Fix only {name} in {path}. {task['rule']}\n"
        f"Failing call: {name}({', '.join(map(encoded, args))}) must return {encoded(want)}. "
        "Preserve every other function and named export. Use built-in JavaScript only.\n"
        + "".join(f"--- {p} ---\n{code}" for p, code in files.items())
    )
    chat = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    folder = output / name
    folder.mkdir()
    drafts = {}
    public = {}

    def save(candidate):
        key = digest(candidate)
        if key not in drafts:
            drafts[key] = candidate
            (folder / f"{key}.json").write_text(encoded(candidate), encoding="utf-8")
        return key

    start = save(files)
    public[start] = initial
    proposals = {}
    stats = {}

    def request(label, history, instruction):
        stats[label] = []
        try:
            code, new = ask(model, history, instruction, stats[label])
        except TokenLimit:
            return None, None
        (folder / f"{label}.txt").write_text(code, encoding="utf-8", newline="\n")
        return code, new

    def submit(mode, candidate, reason="limit"):
        proposals[mode] = (
            {"state": "applied", "draft": save(candidate)}
            if candidate is not None
            else {"state": reason, "draft": None}
        )

    def file_instruction(p):
        return f"Return the entire updated {p} in one javascript code block. Include all existing functions. No explanations."

    # One shared write isolates the effect of replacing the second file.
    code, continuation = request("target", chat, file_instruction(path))
    target = {**files, path: code} if code else None
    submit("file", target)
    full = None
    if target:
        companion, _ = request("companion", continuation, file_instruction(other))
        if companion:
            full = {**target, other: companion}
    submit("full", full)

    code, _ = request(
        "function",
        chat,
        f"Return just the complete export function {name} declaration in one javascript code block. No other declarations or explanations.",
    )
    if code:
        result = backend.execute(
            {
                "stage": "splice",
                "exercise": "edits",
                "files": files,
                "path": path,
                "name": name,
                "code": code,
            },
            LIMITS,
            30,
        )["result"]
        submit(
            "function",
            {**files, path: result["updated"]} if "updated" in result else None,
            result.get("invalid"),
        )
    else:
        submit("function", None)

    patch, _ = request(
        "diff",
        chat,
        f"Return only a unified Git diff against the supplied {path}. Start with --- a/{path} and +++ b/{path} on separate lines. Use @@ -old,count +new,count @@ with exact line numbers and counts. Prefix unchanged lines with a space, deleted lines with - and added lines with +. No explanations.",
    )
    if patch:
        try:
            updated = patch_file(files[path], path, patch)
        except ValueError as exc:
            submit("diff", None, str(exc))
        else:
            submit("diff", {**files, path: updated})
    else:
        submit("diff", None)

    for key, candidate in drafts.items():
        if key not in public:
            public[key] = check(backend, candidate, spec, "public")
    proposals["rollback"] = guard(proposals["full"], start, public)
    # No hidden inputs are supplied until every edit and the rollback decision are fixed.
    failed = {
        key: public[key] + check(backend, candidate, spec, "hidden")
        for key, candidate in drafts.items()
    }
    row = {
        "task": name,
        "prompt": digest(prompt),
        "start": start,
        "failed": failed,
        "methods": proposals,
        "usage": stats,
    }
    return row


def guard(full, start, public):
    key = full["draft"]
    if key and set(public[key]) - set(public[start]):
        return {"state": "restored", "draft": start}
    return full.copy()


def run_edits(backend, model, names, output):
    spec, reference = load_edits(backend.root)
    output.mkdir(parents=True)
    data = {
        "model": model.name,
        "digest": model.digest,
        "options": OPTIONS,
        "seconds": model.seconds,
        "image": backend.image,
        "suite": digest([spec, reference]),
        "rows": [],
    }
    for name in names:
        print(name, flush=True)
        started = time.perf_counter()
        row = run_task(backend, model, spec, reference, name, output)
        row["elapsed_ms"] = round((time.perf_counter() - started) * 1000)
        data["rows"].append(row)
        (output / "edits.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return data
