"""Exercise the installed policy in a disposable Git consumer with APM 1.0.2."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class PolicyDistribution(unittest.TestCase):
    def test_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(__file__).resolve().parents[1]
            package = Path(tmp) / "package"
            for folder in ("skills", ".claude-plugin", "scripts/policy", "policy", ".github/workflows"):
                shutil.copytree(source / folder, package / folder)
            root = Path(tmp) / "consumer"
            root.mkdir()

            def run(*args):
                subprocess.run(args, cwd=root, check=True)

            run("git", "init", "-q")
            hook = root / ".git/hooks/commit-msg"
            hook.parent.mkdir(exist_ok=True)
            original = b"#!/bin/sh\necho called > original-called\n"
            hook.write_bytes(original)
            hook.chmod(0o755)
            existing = {"hooks": {"PreToolUse": [
                {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo existing"}]}
            ]}}
            settings = [root / ".claude/settings.json", root / ".codex/hooks.json"]
            for path in settings:
                path.parent.mkdir(exist_ok=True)
                path.write_text(json.dumps(existing), encoding="utf-8")
            run("apm", "install", "../package", "--target", "codex,claude", "--skill", "fix-bug")
            installer = "python -B apm_modules/_local/package/scripts/policy/install.py"
            manifest = root / "apm.yml"
            scripts = ("scripts:\n  naming: " + installer +
                       "\n  naming-hooks: " + installer + " --agent-hook claude --agent-hook codex" +
                       "\n  naming-remove: " + installer + " --uninstall")
            manifest.write_text(manifest.read_text(encoding="utf-8").replace("scripts: {}", scripts),
                                encoding="utf-8")
            run("apm", "run", "naming")
            self.assertNotEqual(hook.read_bytes(), original)
            self.assertTrue((root / ".github/workflows/policy-check.yml").is_file())
            for path in settings:
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), existing)
            run("git", "checkout", "-b", "docs/6-test")
            (root / "message").write_text("docs: test (#6)\n", encoding="utf-8")
            run("git", "hook", "run", "commit-msg", "--", "message")
            self.assertTrue((root / "original-called").exists())
            local = root / "policy/local.json"
            local.write_bytes(local.read_bytes() + b"\n")
            expected = local.read_bytes()
            for _ in range(2):
                run("apm", "run", "naming-hooks")
                for path in settings:
                    self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]), 2)
            run("apm", "run", "naming-remove")
            self.assertEqual(hook.read_bytes(), original)
            self.assertEqual(local.read_bytes(), expected)
            for path in settings:
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), existing)
            self.assertFalse((root / ".github/workflows/policy-check.yml").exists())


if __name__ == "__main__":
    unittest.main()
