"""Read the edit experiment without running any submitted JavaScript."""

import json
import re
from collections import Counter

from .edits import MODES, guard, inject, load_edits, patch_file
from .feedback import digest
from .feedback_report import open_run


def verify(row, folder, spec, reference):
    name = row["task"]
    base = inject(spec, reference, name)
    path = spec[name]["file"]
    methods = row["methods"]
    start = row["start"]
    if set(methods) != set(MODES) or start != digest(base):
        raise ValueError("Ausgangscode oder Varianten stimmen nicht")
    ids = {f"{n}/public/0" for n in spec}
    all_ids = ids | {
        f"{n}/hidden/{i}" for n, entry in spec.items() for i in range(len(entry["hidden"]))
    }
    failed = row["failed"]
    if set(failed) != {start, *(m["draft"] for m in methods.values() if m["draft"])}:
        raise ValueError("Entwürfe fehlen")
    drafts = {}
    public = {}
    for key, errors in failed.items():
        if (
            not re.fullmatch("[a-f0-9]{64}", key)
            or len(set(errors)) != len(errors)
            or not set(errors) <= all_ids
        ):
            raise ValueError("Ungültige Prüfergebnisse")
        files = json.loads((folder / f"{key}.json").read_bytes())
        if set(files) != set(base) or digest(files) != key:
            raise ValueError("Prüfsumme des Entwurfs stimmt nicht")
        drafts[key] = files
        public[key] = ids.intersection(errors)
    if public[start] != {f"{name}/public/0"} or any(
        not k.startswith(name + "/") for k in failed[start]
    ):
        raise ValueError("Ausgangsfehler nicht isoliert")
    if guard(methods["full"], start, public) != methods["rollback"]:
        raise ValueError("Rücknahme widerspricht den öffentlichen Tests")
    for mode, proposal in methods.items():
        key = proposal["draft"]
        if not key:
            if proposal["state"] in ("applied", "restored"):
                raise ValueError("Abgabe fehlt")
            continue
        if mode != "rollback" and proposal["state"] != "applied":
            raise ValueError("Abgabe widerspricht Status")
        files = drafts[key]
        if mode in ("file", "function", "diff") and any(
            files[p] != base[p] for p in base if p != path
        ):
            raise ValueError("Änderung außerhalb der Zieldatei")
        if mode == "diff":
            patch = (folder / "diff.txt").read_bytes().decode()
            if patch_file(base[path], path, patch) != files[path]:
                raise ValueError("Patch passt nicht zum Entwurf")
        if mode in ("file", "full"):
            if files[path] != (folder / "target.txt").read_bytes().decode():
                raise ValueError("Die Zieldatei ist nicht identisch")
            if mode == "full":
                other = next(p for p in base if p != path)
                if files[other] != (folder / "companion.txt").read_bytes().decode():
                    raise ValueError("Zweite Datei weicht von der Modellantwort ab")
    return drafts


def metrics(row, drafts):
    before = set(row["failed"][row["start"]])
    for proposal in row["methods"].values():
        key = proposal["draft"]
        after = set(row["failed"][key]) if key else before
        changed = [
            path for path, code in drafts[row["start"]].items() if key and drafts[key][path] != code
        ]
        proposal.update(
            solved=bool(key and not after),
            fixed=sorted(before - after),
            broken=sorted(after - before),
            changed=sorted(changed),
        )
    return row


def summarize(rows):
    summaries = {}
    for mode in MODES:
        proposals = [r["methods"][mode] for r in rows]
        labels = {
            "full": ["target", "companion"],
            "rollback": ["target", "companion"],
            "file": ["target"],
        }.get(mode, [mode])
        tokens = [
            event.get("eval_count")
            for row in rows
            for label in labels
            for event in row["usage"].get(label, [])
        ]
        summaries[mode] = {
            "attempts": len(rows),
            "solved": sum(p["solved"] for p in proposals),
            "rejected": sum(not p["draft"] for p in proposals),
            "restored": sum(p["state"] == "restored" for p in proposals),
            "regressions": sum(bool(p["broken"]) for p in proposals),
            "broken_cases": sum(len(p["broken"]) for p in proposals),
            "hidden_broken": sum("/hidden/" in key for p in proposals for key in p["broken"]),
            "unchanged": sum(p["state"] == "applied" and not p["changed"] for p in proposals),
            "states": dict(Counter(p["state"] for p in proposals)),
            "output_tokens": sum(tokens) if tokens and None not in tokens else None,
        }
    return summaries


def compare_edits(sources, root):
    spec, reference = load_edits(root)
    models, groups, prompts = {}, {}, {}
    settings = None
    for source in sources:
        with open_run(source, "edits.json") as folder:
            data = json.loads((folder / "edits.json").read_bytes())
            model = data["model"]
            config = {k: data[k] for k in ("suite", "options", "seconds")}
            if data["suite"] != digest([spec, reference]) or (settings and config != settings):
                raise ValueError("Unterschiedliche Aufgaben oder Modelloptionen")
            settings = config
            if models.setdefault(model, data["digest"]) != data["digest"]:
                raise ValueError("Modellversion gewechselt")
            group = groups.setdefault(model, {})
            for row in data["rows"]:
                name = row["task"]
                if (
                    name not in spec
                    or name in group
                    or prompts.setdefault(name, row["prompt"]) != row["prompt"]
                ):
                    raise ValueError("Unbekannte, doppelte oder veränderte Aufgabe")
                drafts = verify(row, folder / name, spec, reference)
                group[name] = {"model": model, "image": data["image"], **metrics(row, drafts)}
    if not groups or any(set(g) != set(spec) for g in groups.values()):
        raise ValueError("Sechs Aufgaben pro Modell erforderlich")
    rows = [groups[m][n] for m in sorted(groups) for n in spec]
    return {"settings": settings, "models": models, "summary": summarize(rows), "rows": rows}


def label(row, mode):
    result = row["methods"][mode]
    if not result["draft"]:
        return "Abgelehnt" if result["state"] != "limit" else "Tokenlimit"
    if result["state"] == "restored":
        return "Zurückgesetzt"
    count = len(row["failed"][result["draft"]])
    return "**Gelöst**" if not count else f"{count} offen (+{len(result['broken'])} neu)"


def save_edits(output, data):
    lines = [
        "# Wie viel Code darf sich ändern?",
        "",
        "| Variante | Gelöst | Abgelehnt oder Limit | Zurückgesetzt | Mit Regression | Neue Fehlerfälle | Ausgabetokens |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode, s in data["summary"].items():
        lines.append(
            f"| {mode} | {s['solved']}/{s['attempts']} | {s['rejected']} | {s['restored']} | {s['regressions']} | {s['broken_cases']} | {s['output_tokens'] or '–'} |"
        )
    lines += [
        "",
        "Eine Regression ist ein zuvor bestandener Fall, der nach der Änderung fehlschlägt. Die Spalte „Mit Regression“ zählt betroffene Abgaben. Die Tokenzahlen enthalten gemeinsam genutzte Antworten und lassen sich daher nicht über alle Zeilen addieren.",
    ]
    for name in sorted(data["models"]):
        lines += [
            "",
            f"## {name}",
            "",
            "| Funktion | Start | " + " | ".join(MODES) + " |",
            "| --- |" + " --- |" * (1 + len(MODES)),
        ]
        for r in data["rows"]:
            if r["model"] == name:
                lines.append(
                    f"| {r['task']} | {len(r['failed'][r['start']])} offen | "
                    + " | ".join(label(r, m) for m in MODES)
                    + " |"
                )
    lines += [
        "",
        "Offen zählt alle fehlgeschlagenen Fälle. Die Zahl in Klammern gibt an, wie viele davon neu sind.",
        "",
    ]
    output.mkdir(parents=True)
    (output / "comparison.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (output / "comparison.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
