"""Run only issue 6 validation 1 against an installed, unmodified APM CLI."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORKFLOWS = {"apm-check-alpha", "apm-check-beta"}
INTERNAL = {"apm-check-text", "apm-check-file"}


def inspect(consumer: Path) -> None:
    print("FILES (relative to consumer):")
    for path in sorted(consumer.rglob("*")):
        if path.is_file():
            print("  " + path.relative_to(consumer).as_posix())
    discovered = set()
    print("DISCOVERY CANDIDATES (.agents/skills/**/SKILL.md):")
    for skill in sorted((consumer / ".agents/skills").rglob("SKILL.md")):
        content = skill.read_text(encoding="utf-8")
        name = re.search(r"^name: (.+)$", content, re.MULTILINE).group(1)
        discovered.add(name)
        print("  " + name)
        print("  directory_is_symlink=" + str(skill.parent.is_symlink()))
        for form, pattern in (
            ("literal", r"`([^`]+/SKILL\.md)`"),
            ("markdown", r"\]\(([^)]+/SKILL\.md)\)"),
        ):
            for reference in re.findall(pattern, content):
                resolved = (skill.parent.resolve() / reference).resolve()
                exists = resolved.is_file()
                inside_consumer = resolved.is_relative_to(consumer)
                print(f"  {form}: {reference} exists={exists} inside_consumer={inside_consumer}")
                if exists:
                    print("    target=" + resolved.relative_to(consumer).as_posix())
                    print("    readable=" + str(bool(resolved.read_text(encoding="utf-8"))))
    print("workflow_set_matches=" + str(discovered == WORKFLOWS))
    print("internal_skills_exposed=" + str(bool(discovered & INTERNAL)))
    print("NOTE: filesystem candidates only; no live Codex skill-list query")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apm", required=True, type=Path)
    parser.add_argument("--run-name", default="run-1")
    args = parser.parse_args()
    apm = args.apm.resolve()
    if Path(args.run_name).name != args.run_name:
        parser.error("run-name must be one directory name")
    run_root = ROOT / ".runtime" / args.run_name
    # Never reuse an installation, so every case checks a fresh deployment.
    run_root.mkdir(parents=True, exist_ok=False)
    # Windows Python resolves ~ from USERPROFILE; APM_HOME alone does not
    # redirect APM's config, lifecycle lock, or deployment receipts.
    profile = run_root / "profile"
    profile.mkdir()
    env = dict(os.environ, USERPROFILE=str(profile), APM_HOME=str(profile / ".apm"),
               APM_CACHE_DIR=str(run_root / "apm-cache"),
               PYTHONIOENCODING="utf-8", NO_COLOR="1", TERM="dumb")
    version = subprocess.run([str(apm), "--version"], env=env, capture_output=True,
                             encoding="utf-8", errors="replace", check=False)
    print(version.stdout.strip())
    print("host=" + sys.platform + " runner_python=" + sys.version.split()[0])
    for case in ("native", "mapped-plugin"):
        print("\nCASE: " + case, flush=True)
        consumer = run_root / case / "consumer"
        package = consumer / "package"
        shutil.copytree(ROOT / "package", package)
        if case == "mapped-plugin":
            # Plugin metadata selects Workflow sources without changing the 3 layers.
            (package / "apm.yml").unlink()
            (package / ".claude-plugin").mkdir()
            shutil.copyfile(ROOT / "plugin.json", package / ".claude-plugin/plugin.json")
        (consumer / "apm.yml").write_text(
            "name: apm-validation-consumer\nversion: 0.0.1\n"
            "targets: [codex]\ndependencies:\n  apm:\n    - path: ./package\n",
            encoding="utf-8")
        command = [str(apm), "install", "--target", "codex"]
        print("COMMAND: apm install --target codex", flush=True)
        result = subprocess.run(command, cwd=consumer, env=env, capture_output=True,
                                encoding="utf-8", errors="replace", check=False)
        print("exit_code=" + str(result.returncode))
        print(result.stdout)
        print(result.stderr)
        inspect(consumer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
