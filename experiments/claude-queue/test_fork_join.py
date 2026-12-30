import os
import unittest
from unittest.mock import patch

import fork_join


class Experiment(unittest.TestCase):
    def setUp(self):
        self.issues = {}
        self.deps = {}
        self.events = []
        self.no_reply = False
        for mock in [patch.dict(os.environ, GITHUB_RUN_ID="42"), patch("fork_join.api", self.api),
                     patch("fork_join.log"), patch("fork_join.time.sleep")]:
            mock.start()
            self.addCleanup(mock.stop)

    def api(self, path, method="GET", **data):
        if path == "issues":
            n = 12 + len(self.issues)
            self.deps[n] = []
            self.issues[n] = dict(number=n, id=100+n, state="open", **data)
            return self.issues[n]
        _, number, *parts = path.split("/")
        n = int(number)
        issue = self.issues[n]
        if not parts:
            if method == "PATCH":
                self.events.append(("close", n))
                issue.update(data)
            return issue
        if parts[0] == "dependencies":
            if method == "POST":
                self.deps[n].append(self.issues[data["issue_id"] - 100])
            return self.deps[n]
        if parts == ["labels"]:
            self.events.append(("send", n))
            return []
        if parts == ["comments"]:
            if self.no_reply:
                return []
            return [dict(user=dict(login="tikuwabuoden"), html_url="test",
                         body="CLAUDE_ACK " + issue["title"].split()[-1] + "\n\n---")]
        self.fail(path)

    def test_sequence(self):
        fork_join.main()
        self.assertEqual(self.events, [("close", 12), ("send", 13), ("send", 14),
                                       ("close", 13), ("close", 14), ("send", 15), ("close", 15)])

    def test_timeout_does_not_release_dependent(self):
        self.no_reply = True
        with patch("fork_join.time.monotonic", side_effect=[0, 211]), self.assertRaises(TimeoutError):
            fork_join.main()
        self.assertEqual(self.events, [("close", 12), ("send", 13), ("send", 14)])
