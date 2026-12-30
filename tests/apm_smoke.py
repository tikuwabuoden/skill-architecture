"""Run with apm-cli 1.0.2 and git on PATH. Uses only disposable directories."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


class Distribution(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(__file__).resolve().parents[1]
            package = Path(tmp) / "package"
            for folder in ("skills", ".claude-plugin"):
                shutil.copytree(source / folder, package / folder)
            root = Path(tmp) / "consumer"
            root.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            keep = {".claude/settings.json": '{}\n', ".git/hooks/pre-commit": "# local\n",
                    "AGENTS.md": "# Existing\n", ".agents/skills/local/SKILL.md": "# Local\n"}
            for path, value in keep.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(value, encoding="utf-8")

            def run(*args):
                subprocess.run(["apm", *args], cwd=root, check=True)
                for path, value in keep.items():
                    self.assertEqual((root / path).read_text(encoding="utf-8"), value)

            def check(names):
                for platform in (".agents", ".claude"):
                    folder = root / platform / "skills"
                    found = {p.parent.name for p in folder.glob("*/SKILL.md")}
                    self.assertEqual(found, names | ({"local"} if platform == ".agents" else set()))
                    for name in names:
                        path = folder / name / "SKILL.md"
                        raw = path.read_text(encoding="utf-8")
                        links = re.findall(r'\]\(([^)]+/SKILL.md)\)', raw)
                        original = (package / "skills/workflows" / name / "SKILL.md").read_text(encoding="utf-8")
                        self.assertEqual(len(links), original.count("/SKILL.md)"))
                        self.assertTrue(links)
                        for link in links:
                            target = (path.parent / link).resolve()
                            self.assertTrue(target.is_file(), target)
                            self.assertIn(root / "apm_modules", target.parents)

            names = {"implement-feature", "explain-implementation", "create-github-issue", "fix-bug"}
            run("install", "../package", "--target", "codex,claude", "--skill", "fix-bug")
            check({"fix-bug"})
            run("install", "--frozen")
            check({"fix-bug"})
            run("install", "../package", *[s for n in sorted(names) for s in ("--skill", n)])
            check(names)
            updated = package / "skills/workflows/implement-feature/SKILL.md"
            with updated.open("a", encoding="utf-8") as stream:
                stream.write("\nUpdated test revision\n")
            run("install", "--force")
            for platform in (".agents", ".claude"):
                deployed = root / platform / "skills/implement-feature/SKILL.md"
                self.assertIn("Updated test revision", deployed.read_text(encoding="utf-8"))
            manifest = root / "apm.yml"
            raw = manifest.read_text(encoding="utf-8")
            manifest.write_text(re.sub(r"(?m)^ + - fix-bug\n", "", raw), encoding="utf-8")
            run("install")
            check(names - {"fix-bug"})
            run("uninstall", "../package")
            check(set())


if __name__ == "__main__":
    unittest.main()
