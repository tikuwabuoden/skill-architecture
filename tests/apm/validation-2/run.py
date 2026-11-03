"""Validate selective Workflow publication and retention of all internal files on Windows."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parent
ALPHA = "apm-check-alpha"


def observe(apm: Path, codex: Path, run_root: Path) -> bool:
    consumer = run_root / "consumer"
    package = consumer / "package"
    shutil.copytree(ROOT / "package", package)
    profile = run_root / "profile"
    profile.mkdir()
    env = dict(os.environ, USERPROFILE=str(profile), APM_HOME=str(profile / ".apm"),
               APM_CACHE_DIR=str(run_root / "apm-cache"),
               PYTHONIOENCODING="utf-8", NO_COLOR="1", TERM="dumb")
    (consumer / "apm.yml").write_text(
        "name: apm-validation-consumer\nversion: 0.0.1\ntargets: [codex]\n",
        encoding="utf-8")
    for command in ([str(apm), "--version"], [str(codex), "--version"]):
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", check=True)
        print(result.stdout.strip())
    print("runner_python=" + sys.version.split()[0])
    command = [str(apm), "install", "./package", "--target", "codex", "--skill", ALPHA]
    print("COMMAND: apm install ./package --target codex --skill " + ALPHA)
    installed = subprocess.run(command, cwd=consumer, env=env, capture_output=True,
                               encoding="utf-8", errors="replace", timeout=120)
    print("apm_exit_code=" + str(installed.returncode))
    print(installed.stdout)
    print(installed.stderr)
    print("FILES (relative to consumer):")
    for path in sorted(consumer.rglob("*")):
        if path.is_file():
            print("  " + path.relative_to(consumer).as_posix())
    print("MANIFEST AFTER INSTALL:")
    print((consumer / "apm.yml").read_text(encoding="utf-8"))

    deployed_root = consumer / ".agents/skills"
    deployed = sorted(p.parent.name for p in deployed_root.rglob("SKILL.md"))
    checks = {"apm_success": installed.returncode == 0,
              "only_alpha_published": deployed == [ALPHA]}
    print("published=" + ",".join(deployed))
    stored = consumer / "apm_modules/_local/package"
    # Compare the complete inventory AND file bytes, including B-only definitions.
    for layer in ("capabilities", "adapters"):
        source_files = {p.relative_to(package).as_posix(): p.read_bytes()
                        for p in (package / "skills" / layer).rglob("*") if p.is_file()}
        stored_files = {p.relative_to(stored).as_posix(): p.read_bytes()
                        for p in (stored / "skills" / layer).rglob("*") if p.is_file()}
        checks[layer + "_all_retained_unchanged"] = bool(source_files) and source_files == stored_files
        print(layer + " retained=" + ",".join(sorted(stored_files)))

    alpha_md = deployed_root / ALPHA / "SKILL.md"
    links = re.findall(r"\]\(([^)]+/SKILL\.md)\)", alpha_md.read_text(encoding="utf-8")) if alpha_md.is_file() else []
    targets = set()
    for link in links:
        target = (alpha_md.parent.resolve() / link).resolve()
        readable = target.is_file() and target.is_relative_to(stored.resolve())
        if readable:
            readable = bool(target.read_text(encoding="utf-8"))
            targets.add(target.relative_to(stored).as_posix())
        print(f"reference={link} readable_in_installed_package={readable}")
    checks["alpha_shared_links_resolve"] = len(links) == 2 and targets == {
        "skills/capabilities/apm-check-text/SKILL.md",
        "skills/adapters/apm-check-file/SKILL.md"}

    # Reuse the already verified read-only RPC helper without editing validation 1.
    # Its normal Codex profile may initialize state/logs; it changes no Skill settings.
    helper = ROOT.parent / "validation-1/list_skills.py"
    listed = subprocess.run([sys.executable, str(helper), "--codex", str(codex),
                             "--consumer", str(consumer)], capture_output=True,
                            encoding="utf-8", errors="replace", timeout=60)
    print("codex_query_exit_code=" + str(listed.returncode))
    print(listed.stdout)
    print(listed.stderr)
    checks["codex_only_alpha_recognized"] = (
        listed.returncode == 0 and re.findall(r"^fixture_names=(.*)$", listed.stdout, re.MULTILINE) == [ALPHA]
        and re.findall(r"^errors=(.*)$", listed.stdout, re.MULTILINE) == ["[]"]
        and "apm-check-alpha scope=repo enabled=True" in listed.stdout)
    for name, passed in checks.items():
        print(f"CHECK {name}={'PASS' if passed else 'FAIL'}")
    return all(checks.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apm", required=True, type=Path)
    parser.add_argument("--codex", required=True, type=Path, help="Native Codex executable")
    parser.add_argument("--run-name", default="run-1")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("this isolation setup is Windows-only")
    if args.run_name in ("", ".", "..") or Path(args.run_name).name != args.run_name:
        parser.error("run-name must be one child directory name")
    run_root = ROOT / ".runtime" / args.run_name
    run_root.mkdir(parents=True, exist_ok=False)
    transcript = io.StringIO()
    passed = False
    with contextlib.redirect_stdout(transcript):
        try:
            passed = observe(args.apm.resolve(), args.codex.resolve(), run_root)
        except Exception:
            traceback.print_exc(file=transcript)
    output = "\n".join(line.rstrip() for line in transcript.getvalue().replace(
        str(ROOT), "<validation-2>").splitlines()) + "\n"
    # Persist plain-text evidence even when install, discovery, or a check fails.
    (run_root / "observed.txt").write_text(output, encoding="utf-8")
    print(output)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
