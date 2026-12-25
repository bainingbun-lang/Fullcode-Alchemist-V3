from __future__ import annotations

import json
import time
from pathlib import Path

from fca.build.universal import build

LEVELS = ("verificado", "compilado", "fallo", "sin herramienta", "sin ruta")


def classify(item: dict, expected: str) -> str:
    if item["status"] not in ("built", "cached"):
        return {"unavailable": "sin herramienta", "unsupported": "sin ruta"}.get(item["status"], "fallo")
    run = item.get("run")
    if run is None or run["status"] == "not-run":
        return "compilado"
    printed = (run.get("stdout", "") + run.get("stderr", "")).splitlines()
    return "verificado" if run["status"] == "passed" and expected in [line.strip() for line in printed] else "fallo"


def _reason(item: dict) -> str:
    if item["status"] in ("built", "cached"):
        run = item.get("run", {})
        return run.get("reason") or (run.get("stderr", "") or run.get("stdout", "")).strip()[-200:]
    kinds = {"failed": 0, "untrusted": 1, "unavailable": 2}
    attempt = min(item["attempts"], key=lambda entry: kinds.get(entry["status"], 3))
    errors = [entry["message"] for entry in attempt.get("diagnostics", []) if entry["severity"] == "error"]
    return "; ".join([attempt["reason"], *errors[:2]])[:300]


def run_matrix(fixtures: Path, output: Path, record: Path, pairs, *, online=False, timeout=240) -> list[dict]:
    saved = json.loads(record.read_text()) if record.is_file() else {"schema_version": 1, "results": []}
    rows = {(row["fixture"], row["target"]): row for row in saved["results"]}
    done = []
    for name, target in pairs:
        try:
            report = build(fixtures / name, output / name, (target,), trust=True, online=online, run=True, timeout=timeout)
            item = report["results"][0]
        except ValueError as exc:
            item = {"target": target, "status": "failed", "attempts": [{"status": "failed", "reason": str(exc)}]}
        level = classify(item, f"fca {name} 42")
        row = {"fixture": name, "target": item["target"], "level": level, "adapter": item.get("adapter", ""),
               "plan": item.get("plan", ""), "engine": item.get("run", {}).get("engine", ""),
               "format": " ".join(filter(None, (item["artifacts"][0]["format"], item["artifacts"][0]["arch"]))) if item.get("artifacts") else "",
               "reason": "" if level == "verificado" else _reason(item), "date": time.strftime("%Y-%m-%d")}
        rows[(name, row["target"])] = row
        done.append(row)
        saved["results"] = [rows[key] for key in sorted(rows)]
        temporary = record.with_suffix(".tmp")
        temporary.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n")
        temporary.replace(record)
        print(f"{level:<16}{name:<14}{row['target']:<26}{row['plan']:<20}{row['reason'][:140]}", flush=True)
    return done
