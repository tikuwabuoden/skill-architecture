"""Install the Claude queue from a trusted, committed skill-architecture checkout."""
from pathlib import Path
import subprocess
import sys

SOURCE = "tikuwabuoden/skill-architecture"
ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ".github/workflows/claude-queue.yml"


def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, encoding="utf-8").strip()


def main():
    repo = run("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    if repo.split("/")[0].casefold() != run("gh", "api", "user", "--jq", ".login").casefold():
        sys.exit("Run this in a repository owned by the signed-in user.")
    target = Path(run("git", "rev-parse", "--show-toplevel")) / WORKFLOW
    origin = run("git", "remote", "get-url", "origin").removesuffix(".git")
    if origin not in (f"https://github.com/{repo}", f"git@github.com:{repo}", f"ssh://git@github.com/{repo}"):
        sys.exit("The default GitHub repository differs from origin.")
    sha = run("git", "rev-parse", "HEAD", cwd=ROOT)
    doc = run("git", "show", f"{sha}:docs/claude-queue.md", cwd=ROOT)
    template = doc.split("```yaml\n")[-1].split("```")[0]
    prompt = doc.split("```text\n")[1].split("```")[0]
    if repo != SOURCE:
        run("gh", "api", f"repos/{SOURCE}/contents/{WORKFLOW}?ref={sha}", "--silent")
        content = template.replace("<commit-sha>", sha)
        if target.exists() and target.read_text(encoding="utf-8") != content:
            sys.exit(f"Existing workflow differs. Review it before updating: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("x", encoding="utf-8", newline="\n") as out:
                out.write(content)
        print(f"Commit and merge {target} to activate the workflow.")
    labels = run("gh", "api", "--paginate", f"repos/{repo}/labels?per_page=100", "--jq", ".[].name")
    existing = {name.casefold() for name in labels.splitlines()}
    for state in ("queue", "go", "running", "review", "blocked"):
        name = "claude-" + state
        if name not in existing:
            run("gh", "label", "create", name, "--repo", repo)
    key = "CLAUDE_QUEUE_ENABLED"
    endpoint = f"repos/{repo}/actions/variables"
    names = run("gh", "api", "--paginate", endpoint + "?per_page=100", "--jq", ".variables[].name")
    if key not in {name.upper() for name in names.splitlines()}:
        # Create only. Never overwrite a setting changed after the list request.
        run("gh", "api", "--method", "POST", endpoint, "-f", f"name={key}", "-f", "value=true")
    else:
        print(f"Keeping existing {key} setting.")
    print(f"/schedule {repo} 専用の Claude Queue タスクを作成し，既存なら更新してください．"
          "時刻指定なしで，このリポジトリの issues.labeled のみをトリガーにしてください．"
          "可能なら追加ラベルを claude-go に限定し，重複トリガーを作らないでください．"
          "不要なコネクタは外してください．設定後はタスクのURLを返してください．"
          "以下を実行時の指示として保存してください． " + " ".join(prompt.splitlines()))


if __name__ == "__main__":
    main()
