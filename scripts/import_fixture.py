"""Import the task inputs from a local wiki-search clone, without checking out a branch."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

BASE = "a14679399d091b5d96b7a030923a729b9dffc5d4"
SOLUTION = "5bb3358e6599de08a3837704cd2963ac130009a1"
TASK = Path(__file__).resolve().parents[1] / "tasks/wiki-search/001-alias-fallback"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read(commit, path):
        return subprocess.check_output(
            [
                "git",
                "--no-replace-objects",
                "-C",
                str(args.repository),
                "cat-file",
                "blob",
                f"{commit}:{path}",
            ]
        )

    def save(name, data):
        path = TASK / name
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"Abweichung in {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    hashes = {}
    for name in (
        "src/search.js",
        "src/german.js",
        "src/keyword.js",
        "data/expansion.json",
        "data/corpus.json",
    ):
        content = read(BASE, name)
        save("fixture/" + name, content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    stub = (TASK / "fixture/src/release.js").read_bytes()
    hashes["src/release.js"] = hashlib.sha256(stub).hexdigest()
    manifest = json.dumps({"commit": BASE, "files": hashes}, sort_keys=True, indent=2)
    save("snapshot.json", (manifest + "\n").encode())
    save("solutions/reference.js", read(SOLUTION, "src/release.js"))
    report = json.loads(read(SOLUTION, "results/final.json"))
    if not report["decisions"]["narrow"]["passed"]:
        raise ValueError("Keine freigegebene Referenz")
    cases = [
        {
            "id": row["id"],
            "query": row["query"],
            "expected": row["results"]["words"]["narrow"]["ids"],
        }
        for group in report["sets"].values()
        for row in group["rows"]
    ]
    text = json.dumps(cases, ensure_ascii=False, indent=2) + "\n"
    save("checks/regression.json", text.encode())
    print(f"{len(cases)} Eingaben aus Wiki Search")


if __name__ == "__main__":
    main()
