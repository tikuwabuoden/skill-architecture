"""Query Codex discovery without starting a model turn or saving RPC JSON."""

import argparse
import json
from pathlib import Path
import queue
import subprocess
import threading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", type=Path, required=True, help="Native Codex executable")
    parser.add_argument("--consumer", type=Path, required=True)
    args = parser.parse_args()
    consumer = args.consumer.resolve()
    process = subprocess.Popen([str(args.codex.resolve()), "app-server", "--stdio"],
                               cwd=consumer, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               text=True, encoding="utf-8")
    messages = queue.Queue()

    def reader():
        for line in process.stdout:
            messages.put(json.loads(line))
        messages.put(None)

    threading.Thread(target=reader, daemon=True).start()

    def send(message):
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    def receive(request_id):
        while True:
            message = messages.get(timeout=45)
            if message is None:
                raise RuntimeError("Codex exited before responding")
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(str(message["error"]))
                return message["result"]

    try:
        send({"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "apm-validation", "version": "0.0.1"}}})
        receive(1)
        send({"method": "initialized", "params": {}})
        send({"id": 2, "method": "skills/list", "params": {
            "cwds": [str(consumer)], "forceReload": True}})
        result = receive(2)
        print("METHOD: skills/list forceReload=true")
        for entry in result["data"]:
            skills = entry["skills"]
            fixture_skills = [s for s in skills if s["name"].startswith("apm-check-")]
            for skill in fixture_skills:
                print(f"{skill['name']} scope={skill.get('scope')} enabled={skill.get('enabled')}")
                print("  " + skill["path"])
            print("fixture_names=" + ",".join(sorted(s["name"] for s in fixture_skills)))
            print("errors=" + str(entry.get("errors", [])))
    finally:
        process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    main()
