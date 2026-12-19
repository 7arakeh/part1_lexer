"""Characterization harness for the MIPS compiler.

Compiles every ``tests/**/sample*.txt`` program with every optimization flag
and records, for each (sample, config) pair:

* the instruction-line count reported by ``--stats``
* a SHA-256 of the generated ``.asm`` text (LF-normalized, so the result does
  not depend on the platform's line endings)

The recorded values live in ``tests/baseline_manifest.json`` and act as a
guardrail: any refactor must keep them byte-for-byte identical.

Usage
-----
    python tests/run_checks.py            # compare against the manifest
    python tests/run_checks.py --update   # (re)write the manifest

Exit codes: 0 = match, 1 = drift / missing manifest, 2 = usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = Path(__file__).resolve().parent / "baseline_manifest.json"
COMPILER = ROOT / "compiler.py"
CONFIGS = ["none", "cf", "cp", "dce", "sr", "peep"]
SCHEMA = 1

STATS_RE = re.compile(
    r"^\[(?P<flag>\w+)\] Instructions in \.asm: (?P<count>\d+)$", re.MULTILINE
)


def find_samples() -> list[Path]:
    """Return one path per sample, tolerating the legacy nested layout."""
    by_name: dict[str, Path] = {}
    for path in ROOT.joinpath("tests").rglob("sample*.txt"):
        by_name.setdefault(path.name, path)
    return [by_name[name] for name in sorted(by_name, key=_sample_number)]


def _sample_number(name: str) -> int:
    match = re.search(r"(\d+)$", Path(name).stem)
    return int(match.group(1)) if match else 0


def compile_one(sample: Path, flag: str, outdir: Path) -> dict[str, object]:
    """Compile one (sample, flag) pair and describe the result."""
    out = outdir / f"{sample.stem}_{flag}.asm"
    proc = subprocess.run(
        [sys.executable, str(COMPILER), str(sample), "-o", str(out), "--opt", flag, "--stats"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    if proc.returncode != 0:
        message = (proc.stderr or proc.stdout).strip().splitlines()
        return {
            "instructions": None,
            "sha256": None,
            "error": message[0] if message else f"exit {proc.returncode}",
        }

    match = STATS_RE.search(proc.stdout)
    if match is None:
        return {"instructions": None, "sha256": None, "error": "stats line not found"}

    text = out.read_text(encoding="utf-8")  # universal newlines -> LF
    return {
        "instructions": int(match.group("count")),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "error": None,
    }


def build_manifest() -> dict[str, object]:
    samples: dict[str, dict[str, dict[str, object]]] = {}
    with tempfile.TemporaryDirectory(prefix="mips_char_") as tmp:
        outdir = Path(tmp)
        for sample in find_samples():
            key = sample.relative_to(ROOT).as_posix()
            samples[key] = {flag: compile_one(sample, flag, outdir) for flag in CONFIGS}
    return {"schema": SCHEMA, "configs": CONFIGS, "samples": samples}


def compare(expected: dict, actual: dict) -> list[str]:
    problems: list[str] = []

    if expected.get("schema") != SCHEMA:
        problems.append(f"manifest schema {expected.get('schema')!r} != {SCHEMA}")
    if expected.get("configs") != CONFIGS:
        problems.append(f"manifest configs {expected.get('configs')!r} != {CONFIGS}")

    exp_samples = expected.get("samples", {})
    act_samples = actual.get("samples", {})

    for name in sorted(set(exp_samples) | set(act_samples)):
        if name not in act_samples:
            problems.append(f"{name}: in manifest but not produced by this run")
            continue
        if name not in exp_samples:
            problems.append(f"{name}: produced by this run but missing from manifest")
            continue
        for flag in CONFIGS:
            exp = exp_samples[name].get(flag)
            act = act_samples[name].get(flag)
            if exp != act:
                problems.append(f"{name} [{flag}]: expected {exp} got {act}")

    return problems


def describe(manifest: dict) -> None:
    samples = manifest.get("samples", {})
    total = len(samples) * len(CONFIGS)
    failing = sum(
        1
        for per_flag in samples.values()
        for record in per_flag.values()
        if record.get("error") is not None
    )
    print(f"samples: {len(samples)}  configs: {len(CONFIGS)}  checks: {total}")
    if failing:
        print(f"compile errors recorded: {failing} (see 'error' entries in the manifest)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Characterization checks for the MIPS compiler.")
    parser.add_argument(
        "--update",
        action="store_true",
        help="Rewrite tests/baseline_manifest.json from the current compiler output",
    )
    args = parser.parse_args(argv)

    actual = build_manifest()

    if args.update:
        MANIFEST.write_text(json.dumps(actual, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"manifest updated: {MANIFEST.relative_to(ROOT).as_posix()}")
        describe(actual)
        return 0

    if not MANIFEST.exists():
        print(f"missing manifest: {MANIFEST.relative_to(ROOT).as_posix()} (run with --update)")
        return 1

    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))
    describe(actual)

    problems = compare(expected, actual)
    if problems:
        print(f"\nDRIFT: {len(problems)} difference(s) vs manifest")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("OK: compiler output matches the manifest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
