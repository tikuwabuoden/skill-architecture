import json
import os
from pathlib import Path
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from planner import Task, ready


class QueueTest(unittest.TestCase):
    def test_fork_and_join(self):
        tasks = {1: Task("review"), 2: Task("queue", (1,)), 3: Task("queue", (1,)),
                 4: Task("queue", (2, 3))}
        self.assertEqual(ready(tasks), [])
        tasks[1] = Task("completed")
        self.assertEqual(ready(tasks), [2, 3])
        tasks.update({2: Task("go"), 3: Task("running"), 5: Task("queue")})
        self.assertEqual(ready(tasks), [])
        tasks[2] = Task("review")
        self.assertEqual(ready(tasks), [5])
        tasks[2] = Task("completed")
        self.assertEqual(ready(tasks), [5])
        tasks[3] = Task("completed")
        self.assertEqual(ready(tasks), [4, 5])
        tasks[4] = Task("go")
        self.assertEqual(ready(tasks), [5])

    def test_unresolved_or_cancelled(self):
        tasks = {1: Task("not_planned"), 2: Task("queue", (1,)), 3: Task("queue", (9,)),
                 4: Task("queue", (5,)), 5: Task("queue", (4,)), 6: Task("failed")}
        self.assertEqual(ready(tasks), [])


class ProbeTest(unittest.TestCase):
    def run_probe(self, previous=False):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/claude-trigger-probe.yml"
        code = textwrap.dedent(path.read_text(encoding="utf-8").split("run: |\n", 1)[1])
        prior = {"title": "[Claude probe #8] 41", "html_url": "previous"}
        replies = [[[], [prior] if previous else []], [[]], {}, {"number": 17, "html_url": "test"}, []]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, GITHUB_REPOSITORY="org/test", GITHUB_RUN_ID="42",
            GITHUB_STEP_SUMMARY=str(Path(tmp) / "summary")
        ), patch("subprocess.check_output", side_effect=map(json.dumps, replies)) as gh:
            if previous:
                with self.assertRaises(SystemExit):
                    exec(code, {})
                self.assertEqual(gh.call_count, 1)
            else:
                exec(code, {})
                posts = [(c.args[0][2], json.loads(c.kwargs["input"])) for c in gh.call_args_list
                         if "--method" in c.args[0]]
                self.assertEqual(len(posts), 3)
                self.assertNotIn("labels", posts[1][1])
                self.assertEqual(posts[2], ("repos/org/test/issues/17/labels", {"labels": ["claude-task"]}))

    def test_label_only_new_issue(self):
        self.run_probe()

    def test_stop_if_probe_open(self):
        self.run_probe(previous=True)
