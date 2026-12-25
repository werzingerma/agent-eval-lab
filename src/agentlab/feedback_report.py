"""Validate and summarize paired feedback runs without executing any submitted code."""

import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from zipfile import Path as ZipPath
from zipfile import ZipFile

from .benchmark import event_usage
from .feedback import Feedback, digest, message, public_cases
from .grading import Cases
from .snapshot import snapshot
from .workshop import display


@contextmanager
def open_run(path, filename="feedback.json"):
    if path.is_dir():
        yield path
        return
    with ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.endswith("/" + filename)]
        if len(names) != 1:
            raise ValueError(f"Genau ein Lauf mit {filename} pro ZIP erwartet: {path}")
        yield ZipPath(archive, names[0]).parent


def verify_submission(folder, model, label, submission, cases):
    events = [json.loads(line) for line in (folder / f"{label}.jsonl").read_bytes().splitlines()]
    if not events or events[0].get("model") != model:
        raise ValueError("Fehlendes oder fremdes Modellprotokoll")
    stats = event_usage(events)
    if any(stats[k] != submission[k] for k in ("input_tokens", "output_tokens")):
        raise ValueError("Abweichende Tokenzahlen")
    key = submission["draft"]
    score = submission["score"]
    if key is None:
        if events[-1].get("done_reason") != "length" or score["outcome"] != "limit":
            raise ValueError("Unbelegtes Tokenlimit")
        return
    if stats["drafts"] != [key] or len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise ValueError("Abweichender Entwurf")
    if digest(json.loads((folder / f"{key}.json").read_bytes())) != key:
        raise ValueError("Prüfsumme des Entwurfs stimmt nicht")
    if score["outcome"] == "candidate_error":
        return
    ids = {
        f"{name}/{case['id']}"
        for name in ("contract", "regression")
        for case in getattr(cases, name)
    }
    failed = set(score["failed"])
    if (
        not failed <= ids
        or len(failed) != len(score["failed"])
        or score["passed"] != len(ids - failed)
        or score["outcome"] != ("failed" if failed else "solved")
    ):
        raise ValueError("Unplausible Endnote")


def verify_row(task, row, model, root):
    cases = Cases.load(task)
    probes = public_cases(task, cases)
    if (
        row["snapshot"] != snapshot(task).digest
        or row["prompt_sha256"] != hashlib.sha256(task.prompt.encode()).hexdigest()
        or row["checks_sha256"] != digest([cases.contract, cases.regression])
        or row["public_sha256"] != digest(probes)
    ):
        raise ValueError(f"Unterschiedlicher Aufgabenstand: {task.spec.id}")
    folder = root / task.spec.id
    initial = row["initial"]
    verify_submission(folder, model, "initial", initial, cases)
    if initial["draft"] is None:
        status = "limit"
    else:
        results = row["public"]
        if [(r["input"], r["expected"], r["rule"]) for r in results] != probes:
            raise ValueError("Falsche öffentliche Beispiele")
        for r in results:
            if r["passed"] != (r["error"] is None and digest(r["actual"]) == digest(r["expected"])):
                raise ValueError("Ungültiges Beispielergebnis")
        status = "pass" if all(r["passed"] for r in results) else "revise"
    if row["status"] != status or set(row["branches"]) != (
        set(Feedback) if status == "revise" else set()
    ):
        raise ValueError("Unvollständige oder unerwartete Korrekturen")
    for mode, branch in row["branches"].items():
        if branch["feedback"] != message(Feedback(mode), row["public"], row["issues"]):
            raise ValueError("Abweichendes Feedback")
        verify_submission(folder, model, mode, branch, cases)
    return "contract/" + cases.contract[0]["id"]


def summarize(rows, public_ids):
    revised = [r for r in rows if r["status"] == "revise"]
    comparable = [
        r
        for r in revised
        if all("passed" in s["score"] for s in [r["initial"], *r["branches"].values()])
    ]

    def solved(s):
        return s["score"]["outcome"] == "solved"

    def tokens(group):
        return {
            key: sum(s[key] for s in group) if all(s[key] is not None for s in group) else None
            for key in ("input_tokens", "output_tokens")
        }

    result = {
        "attempts": len(rows),
        "revised": len(revised),
        "comparable": len(comparable),
        "initial_solved": sum(solved(r["initial"]) for r in rows),
        "initial_limits": sum(r["status"] == "limit" for r in rows),
        "initial_tokens": tokens([r["initial"] for r in rows]),
        "methods": {},
    }
    for mode in Feedback:
        branches = [r["branches"][mode] for r in revised]
        fixed = broken = 0
        for row in comparable:
            before = set(row["initial"]["score"]["failed"])
            after = set(row["branches"][mode]["score"]["failed"])
            public = {public_ids[row["task"]]}
            fixed += len(before - after - public)
            broken += len(after - before - public)
        result["methods"][mode.value] = {
            "solved": sum(solved(r["branches"].get(mode, r["initial"])) for r in rows),
            "gained": sum(
                solved(r["branches"][mode]) and not solved(r["initial"]) for r in revised
            ),
            "lost": sum(not solved(r["branches"][mode]) and solved(r["initial"]) for r in revised),
            "unchanged": sum(
                r["initial"]["draft"] == r["branches"][mode]["draft"] for r in revised
            ),
            "limits": sum(s["score"]["outcome"] == "limit" for s in branches),
            "hidden_fixed": fixed,
            "hidden_broken": broken,
            **tokens(branches),
        }
    return result


def collect(sources, tasks):
    catalog = {t.spec.id: t for t in tasks if t.workshop}
    models, groups, public_ids = {}, {}, {}
    config = None
    for path in sources:
        with open_run(path) as root:
            data = json.loads((root / "feedback.json").read_bytes())
            name = data["model"]
            settings = {k: data[k] for k in ("schema", "options", "seconds")}
            if data["schema"] != 1 or (config is not None and settings != config):
                raise ValueError("Unterschiedliche Einstellungen")
            config = settings
            if models.setdefault(name, data["digest"]) != data["digest"]:
                raise ValueError("Modellversion gewechselt")
            group = groups.setdefault(name, {})
            for row in data["tasks"]:
                key = row["task"]
                if key not in catalog or key in group:
                    raise ValueError(f"Unbekannte oder doppelte Aufgabe: {key}")
                public_ids[key] = verify_row(catalog[key], row, name, root)
                group[key] = {**row, "model": name, "image": data["image"]}
    if not groups or any(set(g) != set(catalog) for g in groups.values()):
        raise ValueError("Je Modell wird der gesamte Workshop benötigt")
    rows = [groups[name][key] for name in sorted(groups) for key in sorted(catalog)]
    return {
        "settings": config,
        "models": models,
        "summary": summarize(rows, public_ids),
        "rows": rows,
    }


def save_comparison(output: Path, data):
    s = data["summary"]
    lines = [
        "# Feedback im Vergleich",
        "",
        (
            f"{s['attempts']} Erstentwürfe, {s['initial_solved']} gelöst, {s['initial_limits']} am Tokenlimit. "
            f"{s['revised']} Entwürfe bekamen je fünf unabhängige Korrekturversuche."
        ),
        "",
        "| Rückmeldung | Gelöst gesamt | Gewonnen | Verloren | Code identisch | Verdeckte Fälle repariert | Neu kaputt | Ausgabetokens |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode, v in s["methods"].items():
        lines.append(
            f"| {mode} | {v['solved']}/{s['attempts']} | {v['gained']} | {v['lost']} | {v['unchanged']} | {v['hidden_fixed']} | {v['hidden_broken']} | {v['output_tokens'] if v['output_tokens'] is not None else '–'} |"
        )
    lines += [
        "",
        f"Die Ausgabetokens zählen nur die Korrekturen. Der Vergleich der verdeckten Fälle umfasst die {s['comparable']} korrigierten Entwürfe mit vollständigen Testergebnissen in allen Varianten. Das Beispiel aus dem Prompt ist dabei ausgenommen.",
    ]
    for name in sorted(data["models"]):
        lines += [
            "",
            f"## {name}",
            "",
            "| Aufgabe | Start | " + " | ".join(Feedback) + " |",
            "| --- |" + " ---: |" * (1 + len(Feedback)),
        ]
        for row in data["rows"]:
            if row["model"] != name:
                continue
            cells = [display(row["initial"]["score"])]
            cells.extend(
                display(row["branches"][m]["score"]) if row["branches"] else "–" for m in Feedback
            )
            lines.append(
                "| " + row["task"].removeprefix("workshop-") + " | " + " | ".join(cells) + " |"
            )
    lines += [
        "",
        "Ein Strich bedeutet, dass es keine Korrekturrunde gab. Für die Gesamtzahl bleibt in diesem Fall das Ergebnis des Erstentwurfs stehen.",
        "",
    ]
    output.mkdir(parents=True)
    (output / "comparison.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (output / "comparison.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
