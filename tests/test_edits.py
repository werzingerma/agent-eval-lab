import difflib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from agentlab.edit_report import compare_edits, save_edits
from agentlab.edits import LIMITS, check, guard, inject, load_edits, patch_file, run_edits, run_task
from agentlab.ollama import Ollama
from agentlab.sandbox import Backend, Runtime

ROOT = Path(__file__).resolve().parents[1]
SPEC, GOOD = load_edits(ROOT)


@pytest.fixture
def local(tmp_path):
    (tmp_path / ".agentlab").mkdir()
    return Backend(tmp_path, Runtime.LOCAL)


def test_fixture_and_six_repairs(local):
    assert len(SPEC) == 6 and len(GOOD) == 2
    for group in ("public", "hidden"):
        assert not check(local, GOOD, SPEC, group)
    for name in SPEC:
        files = inject(SPEC, GOOD, name)
        assert check(local, files, SPEC, "public") == [name + "/public/0"]
        hidden = check(local, files, SPEC, "hidden")
        assert hidden and all(key.startswith(name + "/") for key in hidden)
        path = SPEC[name]["file"]
        patch = "".join(
            difflib.unified_diff(
                files[path].splitlines(True), GOOD[path].splitlines(True), "a/" + path, "b/" + path
            )
        )
        assert patch_file(files[path], path, patch) == GOOD[path]


def test_function_scope(local):
    def splice(code):
        return local.execute(
            {
                "stage": "splice",
                "exercise": "edits",
                "files": GOOD,
                "name": "slug",
                "path": "src/links.js",
                "code": code,
            },
            LIMITS,
            10,
        )["result"]

    valid = "export function slug(s) { return s.toLowerCase() }"
    assert (
        splice(valid)["updated"]
        == GOOD["src/links.js"].split("export function slug")[0] + valid + "\n"
    )
    for bad in (
        valid + "\nexport function extra() {}",
        "function slug(){}",
        "export function other(){}",
        "export function slug(",
    ):
        assert "invalid" in splice(bad)


@pytest.mark.parametrize(
    "patch",
    [
        "--- a/../x\n+++ b/../x\n@@ -1 +1 @@\n-a\n+b",
        "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-wrong\n+b",
        "--- a/x\n+++ b/x\n@@ -1,2 +1 @@\n-a\n+b",
        "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n--- a/y\n+++ b/y",
    ],
)
def test_bad_patch_rejected(patch):
    with pytest.raises(ValueError):
        patch_file("a\n", "x", patch)


def test_rollback_rejects_even_a_tie():
    public = {"before": ["bug"], "after": ["regression"]}
    full = {"state": "applied", "draft": "after"}
    assert guard(full, "before", public) == {"state": "restored", "draft": "before"}
    assert guard(full, "before", {**public, "after": []}) == full


def test_replay_one_write_and_public_only_guard(monkeypatch, tmp_path, local):
    calls = []
    original = Backend.execute

    def execute(self, payload, limits, seconds):
        # Only the hand-written fixture replies below ever reach local Node.
        if len(payload.get("inputs", [])) == 18:
            assert len(calls) == 4
        return original(local, payload, limits, seconds)

    def chat(self, messages, schema, timeout):
        assert "1001" not in str(messages)
        calls.append(messages)
        content = [
            GOOD["src/links.js"],
            "export function lookup() {return []}",
            GOOD["src/links.js"].split("\n\n")[0],
            "--- a/src/links.js\n+++ b/src/links.js\n@@ -2 +2 @@\n-  return Math.floor(total / size) + 1\n+  return Math.ceil(total / size)",
        ][len(calls) - 1]
        return {"content": content}, {"eval_count": 2, "prompt_eval_count": 5}

    monkeypatch.setattr(Backend, "execute", execute)
    monkeypatch.setattr(Ollama, "chat", chat)
    row = run_task(
        Backend(ROOT, Runtime.DOCKER, "test"),
        Ollama("local", "a", 60),
        SPEC,
        GOOD,
        "pageCount",
        tmp_path,
    )
    assert calls[0][:2] == calls[2][:2] == calls[3][:2]
    assert calls[1][:-2] == calls[0]
    for mode in ("file", "function", "diff"):
        assert row["failed"][row["methods"][mode]["draft"]] == []
    assert row["methods"]["rollback"]["state"] == "restored"
    assert row["methods"]["rollback"]["draft"] == row["start"]
    assert row["failed"][row["methods"]["full"]["draft"]]


def test_report_rechecks_archives_and_rejects_bad_inputs(tmp_path, monkeypatch, local):
    execute = Backend.execute

    def fake_backend(self, payload, limits, seconds):
        return execute(local, payload, limits, seconds)

    def chat(self, messages, schema, timeout):
        instruction = messages[-1]["content"]
        if "entire updated" in instruction:
            path = next(p for p in GOOD if p in instruction)
            text = GOOD[path]
        elif "declaration" in instruction:
            text = "export function wrong() {}"
        else:
            text = "not a patch"
        return {"content": text}, {"eval_count": 7, "prompt_eval_count": 22}

    monkeypatch.setattr(Backend, "execute", fake_backend)
    monkeypatch.setattr(Ollama, "chat", chat)
    folder = tmp_path / "run"
    run_edits(Backend(ROOT, Runtime.DOCKER, "test"), Ollama("local", "hash", 60), SPEC, folder)
    archive = tmp_path / "report.zip"
    with ZipFile(archive, "w") as z:
        for f in folder.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(tmp_path))
    data = compare_edits([archive], ROOT)
    assert data == compare_edits([folder], ROOT)
    assert data["summary"]["file"]["solved"] == 6
    assert data["summary"]["full"]["output_tokens"] == 84
    assert data["summary"]["file"]["output_tokens"] == 42
    assert data["summary"]["function"]["rejected"] == 6
    assert data["summary"]["diff"]["solved"] == 0
    save_edits(tmp_path / "out", data)
    assert (tmp_path / "out/comparison.md").exists()
    with pytest.raises(ValueError, match="doppelte"):
        compare_edits([folder, archive], ROOT)
    report = folder / "edits.json"
    raw = json.loads(report.read_bytes())
    raw["rows"][0]["methods"]["rollback"]["state"] = "restored"
    report.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="Rücknahme"):
        compare_edits([folder], ROOT)
    raw["rows"].pop(0)
    report.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="Sechs"):
        compare_edits([folder], ROOT)
