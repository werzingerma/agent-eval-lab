import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from agentlab.coding import improve
from agentlab.snapshot import TARGET, snapshot
from agentlab.tasks import discover

ROOT = Path(__file__).resolve().parents[1]


def test_archived_submissions_match_retry_trials_and_replay_without_execution():
    experiments = ROOT / "experiments"
    previous = json.loads((experiments / "retries/comparison.json").read_bytes())
    drafts = json.loads((experiments / "tools/drafts.json").read_bytes())
    report = json.loads((experiments / "tools/replay.json").read_bytes())
    original = {
        (model["name"], t["strategy"]): t for model in previous["models"] for t in model["trials"]
    }
    assert len(report) == len(original) == 15
    assert set(drafts) == {r["sha256"] for r in report}
    for digest, code in drafts.items():
        assert hashlib.sha256(code.encode()).hexdigest() == digest
    task = discover(ROOT)[0]
    source = snapshot(task)
    assert source.digest == previous["task"]["snapshot"]
    # Pass old submissions only as JSON data to the parser, never to import().
    script = """
        import { diagnose } from './src/agentlab/diagnostics.mjs'
        import { readFileSync } from 'node:fs'
        const {files,prompt,drafts}=JSON.parse(readFileSync(0,'utf8'))
        const all=Object.entries(drafts).map(([id,code]) =>
           [id,diagnose({...files,'src/release.js':code},prompt).issues])
        process.stdout.write(JSON.stringify(Object.fromEntries(all)))
    """
    payload = {"files": source.files, "prompt": task.prompt, "drafts": drafts}
    actual = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", script],
            input=json.dumps(payload).encode(),
            cwd=ROOT,
            timeout=10,
        )
    )
    for row in report:
        old = original.pop((row["model"], row["strategy"]))
        assert row["sha256"] == old["drafts"][-1]
        assert row["original_error"] == old["candidate_error"]
        assert actual[row["sha256"]] == row["issues"]
    assert sum(bool(row["issues"]) for row in report) == 12


def diagnose(code, tmp_path):
    task = discover(ROOT)[0]
    data = {
        "stage": "diagnose",
        "prompt": task.prompt,
        "files": {**snapshot(task).files, TARGET: code},
    }
    proc = subprocess.run(
        ["node", str(ROOT / "src/agentlab/worker.mjs")],
        cwd=tmp_path,
        input=json.dumps(data).encode(),
        capture_output=True,
        timeout=10,
        check=True,
    )
    return json.loads(proc.stdout)["result"]


@pytest.mark.parametrize(
    ("statement", "issue"),
    [
        ("import {profiles} from './profiles.js'", "path"),
        ("import {profiles} from './search'", "path"),
        ("import {nearby} from './keyword.js'", "export"),
        ("import {data} from '../data/expansion.json' with {type:'json'}", "export"),
        ("import data from '../data/expansion.json'", "attribute"),
        ("import data from '../data/expansion.json' {type:'json'}", "syntax"),
        ("import {keywordSearch} from '../../checks/run.js'", "path"),
    ],
)
def test_invalid_drafts_are_only_parsed(tmp_path, statement, issue):
    result = diagnose(
        statement + "\nexport function completeEmpty() {}\nthrow new Error('executed')", tmp_path
    )
    assert result["issues"][0]["kind"] == issue
    hints = "\n".join(result["symbols"])
    assert "import { keywordSearch } from './keyword.js'" in hints
    assert "keywordSearch(engine, query, profile" in hints
    if "profiles" in statement:
        assert "import { profiles } from './search.js'" in hints
    if "nearby" in statement:
        assert "nearby is private" in hints
    assert "probe-022" not in str(result) and "expected_failures" not in str(result)


def test_reference_and_aliases_pass_static_checks(tmp_path):
    task = discover(ROOT)[0]
    code = (task.folder / "solutions/reference.js").read_text(encoding="utf-8")
    result = diagnose(
        code.replace("import { keywordSearch }", "import { keywordSearch as lookup }").replace(
            "keywordSearch(engine", "lookup(engine"
        ),
        tmp_path,
    )
    assert result["issues"] == []
    assert any("First JSON array item" in s for s in result["snippets"])


def test_repeat_restarts_then_stops_without_rerunning_bad_code():
    calls = []
    events = []

    def check(stage, code):
        calls.append((stage, code))
        assert stage == "diagnose"
        return {
            "issues": [{"detail": "missing module"}],
            "symbols": ["export hint"],
            "snippets": ["actual declaration"],
        }

    def restart(text):
        assert "actual declaration" in text
        return "a"

    result = improve(
        "a", 3, check, lambda text: "a", restart, lambda event, **kwargs: events.append(event)
    )
    assert result == "a"
    assert calls == [("diagnose", "a")]
    assert events == ["diagnose", "duplicate", "restart", "duplicate", "stop", "submit"]


def test_repeated_error_on_new_code_switches_strategy_and_keeps_valid_draft():
    events = []

    def check(stage, code):
        if stage == "preview":
            assert code == "valid"
            return {"passed": False, "problem": "no hits"}
        return {
            "issues": [] if code == "valid" else [{"detail": "bad import"}],
            "symbols": [],
            "snippets": [],
        }

    drafts = iter(["invalid", "also invalid"])
    result = improve(
        "valid",
        3,
        check,
        lambda text: next(drafts),
        lambda text: "still invalid",
        lambda event, **info: events.append((event, info)),
    )
    assert result == "valid"
    assert ("restart", {"reason": "same_diagnostic"}) in events
    assert events[-1][1]["fallback"] is True
