"""Bounded #8 experiment. Only this run's synthetic issues are scheduled."""
import json
import os
import subprocess
import time
from datetime import datetime, timezone

from planner import Task, ready


def api(path, method="GET", **data):
    cmd = ["gh", "api", "--method", method, f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
    if data:
        cmd.extend(["--input", "-"])
    return json.loads(subprocess.check_output(
        cmd, input=json.dumps(data).encode() if data else None, timeout=25))


def log(message):
    print(datetime.now(timezone.utc).isoformat(), message, flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        print(f"- {datetime.now(timezone.utc):%H:%M:%S} UTC {message}", file=out)


def main():
    run = os.environ["GITHUB_RUN_ID"]
    graph = {"A": "", "B": "A", "C": "A", "D": "BC"}
    ids, keys, objects, sent = {}, {}, {}, set()
    for i, name in enumerate(graph, 1):
        key = run + str(i)
        obj = api("issues", "POST", title=f"[Claude probe #8] {key}",
                  body=f"#8 の検証用 {name}．起動時の返信は CLAUDE_ACK {key} のみ．実装作業なし．")
        ids[name] = obj["number"]
        keys[name] = key
        log(f"{name} #{ids[name]} created")
        for parent in graph[name]:
            api(f"issues/{ids[name]}/dependencies/blocked_by", "POST", issue_id=objects[parent])
        objects[name] = obj["id"]

    def batch(expected):
        tasks = {}
        for name, n in ids.items():
            issue = api(f"issues/{n}")
            deps = tuple(d["number"] for d in api(f"issues/{n}/dependencies/blocked_by"))
            if set(deps) != {ids[p] for p in graph[name]}:
                raise RuntimeError(f"Unexpected dependency set for {name}: {deps}")
            if issue["state"] == "closed":
                state = "completed" if issue["state_reason"] == "completed" else "cancelled"
            elif name in sent or name == "A":
                state = "go" if name in sent else "review"
            else:
                state = "queue"
            tasks[n] = Task(state, deps)
        selected = ready(tasks)
        log(f"completed={[k for k,n in ids.items() if tasks[n].state == 'completed']} ready={selected}")
        if selected != sorted(ids[k] for k in expected):
            raise RuntimeError("Unexpected batch, stopping")
        for name in expected:
            if name in sent:
                raise RuntimeError("Duplicate dispatch")
            api(f"issues/{ids[name]}/labels", "POST", labels=["claude-task"])
            sent.add(name)
            log(f"{name} #{ids[name]} labeled")

    def complete(name):
        api(f"issues/{ids[name]}", "PATCH", state="closed", state_reason="completed")
        log(f"{name} #{ids[name]} completed")

    def wait_for(names):
        pending = list(names)
        deadline = time.monotonic() + 210
        while pending:
            for name in pending.copy():
                comments = api(f"issues/{ids[name]}/comments")
                matches = [c for c in comments if c["user"]["login"] == "tikuwabuoden"
                           and c["body"].strip().splitlines()[:1] == [f"CLAUDE_ACK {keys[name]}"]]
                if len(matches) > 1:
                    raise RuntimeError(f"Duplicate response on {name}")
                if matches:
                    log(f"{name} ACK {matches[0]['html_url']}")
                    complete(name)
                    pending.remove(name)
                    if pending:
                        batch("")
            if pending:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Missing ACK: {pending}. No automatic retry.")
                time.sleep(10)

    batch("")
    complete("A")
    batch("BC")
    wait_for("BC")
    batch("D")
    wait_for("D")
    batch("")


if __name__ == "__main__":
    main()
