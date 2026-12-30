"""Exercise the exact Actions step with fake GitHub responses and no network."""
import json
import os
from pathlib import Path
import textwrap
import unittest
from unittest.mock import mock_open, patch


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/policy-check.yml"


class References(unittest.TestCase):
    def fill(self, branch, title, body):
        code = textwrap.dedent(WORKFLOW.read_text().split("run: |\n", 1)[1])
        event = {"pull_request": {"number": 42, "head": {"ref": branch}}}
        current = json.dumps({"title": title, "body": body})
        with patch.dict(os.environ, GITHUB_REPOSITORY="org/project", GITHUB_EVENT_PATH="event"), \
             patch("builtins.open", mock_open(read_data=json.dumps(event))), \
             patch("subprocess.check_output", return_value=current), patch("subprocess.run") as run:
            try:
                exec(code, {})
            except SystemExit as stop:
                self.assertEqual(stop.code, 0)
            if not run.called:
                return {}
            self.assertIn("repos/org/project/pulls/42", run.call_args.args[0])
            return json.loads(run.call_args.kwargs["input"])

    def test_fill_and_retry(self):
        branch = "feat/12-add-login"
        changes = self.fill(branch, "ログイン", None)
        self.assertEqual(changes, {"title": "ログイン (#12)", "body": "Refs #12"})
        self.assertEqual(self.fill(branch, **changes), {})

    def test_preserve_existing_content(self):
        self.assertEqual(self.fill("fix/12-test", "title (#5)", "Refs #5"),
                         {"body": "Refs #5\n\nRefs #12"})
        self.assertEqual(self.fill("fix/12-test", "title", "Details\r\nRefs #12\r\n"),
                         {"title": "title (#12)"})

    def test_skip_without_issue(self):
        for branch in ("feat/no-issue-login", "main", "other"):
            self.assertEqual(self.fill(branch, "title", ""), {})
