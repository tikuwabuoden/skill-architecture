"""Entrypoints called by Git hooks."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

from policy import PolicyError, load_policy
from rules import complete_commit_message, extract_branch_issue, validate_branch


def repository_root(cwd: Path | None = None) -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd,
        text=True, encoding="utf-8", capture_output=True, check=False,
    )
    if result.returncode:
        raise PolicyError("not inside a Git repository")
    return Path(result.stdout.strip()).resolve()


def load_repository_policy(root: Path) -> dict:
    shared = root / "policy" / "shared.json"
    local = root / "policy" / "local.json"
    return load_policy(shared, local if local.is_file() else None)


def branch_issue(root: Path, policy: dict) -> str | None:
    result = subprocess.run(
        ["git", "symbolic-ref", "--quiet", "--short", "HEAD"], cwd=root,
        text=True, encoding="utf-8", capture_output=True, check=False,
    )
    if result.returncode:
        return None
    return extract_branch_issue(result.stdout.strip(), policy)


def pre_push(root: Path, policy: dict, remote: str, url: str) -> int:
    updates = sys.stdin.buffer.read()
    for line in updates.splitlines():
        local_ref, _, destination, _ = line.split()
        if local_ref != b"(delete)" and destination.startswith(b"refs/heads/"):
            validate_branch(destination.removeprefix(b"refs/heads/").decode(), policy)

    # An existing hook must receive the same ref updates and arguments.
    result = subprocess.run(["git", "rev-parse", "--git-path", "hooks/pre-push.policy-original"],
                            cwd=root, text=True, capture_output=True, check=True)
    original = root / result.stdout.strip()
    if original.is_file() and os.access(original, os.X_OK):
        # Git for Windows uses its shell to dispatch executable scripts.
        command = [str(original), remote, url]
        if os.name == "nt":
            command = ["sh", "-c", 'exec "$@"', "pre-push", *command]
        return subprocess.run(command, cwd=root, input=updates, check=False).returncode
    return 0


def process_commit_message(message_path: Path, root: Path) -> str:
    policy = load_repository_policy(root)
    issue = branch_issue(root, policy)
    try:
        original = message_path.read_bytes()
        message = original.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise PolicyError(f"cannot read commit message {message_path}: {exc}") from exc
    updated = complete_commit_message(message, issue, policy)
    if updated.encode("utf-8") != original:
        try:
            message_path.write_bytes(updated.encode("utf-8"))
        except OSError as exc:
            raise PolicyError(f"cannot update commit message {message_path}: {exc}") from exc
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    commit = subparsers.add_parser("commit-msg")
    commit.add_argument("message_file", type=Path)
    branch = subparsers.add_parser("check-branch")
    branch.add_argument("branch_name")
    branch.add_argument("--source", action="store_true", help="disallow permanent-branch exceptions")
    push = subparsers.add_parser("pre-push")
    push.add_argument("remote")
    push.add_argument("url")
    args = parser.parse_args(argv)
    try:
        root = repository_root()
        policy = load_repository_policy(root)
        if args.command == "pre-push":
            return pre_push(root, policy, args.remote, args.url)
        if args.command == "commit-msg":
            process_commit_message(args.message_file, root)
        else:
            validate_branch(args.branch_name, policy, allow_permanent=not args.source)
    except (PolicyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"policy hook: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
