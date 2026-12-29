# skill-architecture

他のシステムやプロジェクトの開発で共通に使える、AIエージェント向けのSkillを整備・提供するリポジトリです。機能追加、不具合修正、実装の説明、GitHub Issue作成などの作業を、利用先のコードや規約に沿って進められるようにします。

もともとはSkillを責務と依存関係で分けるアーキテクチャの導入を試すために作りました。現在は、その設計を土台に、複数のプロジェクトで再利用できるSkillと導入手順を整備しています。あわせて、利用先へ導入できるコミット件名・PRタイトル・ブランチ名の共通命名規約も管理しています。

## リポジトリ単位での導入（APM 1.0.2）

利用先のルートで実行する．以下は配布後の例．`<tag>` は公開済みの固定タグに置換する．

```sh
apm install "tikuwabuoden/skill-architecture#<tag>" --target codex,claude --skill implement-feature
apm install --frozen
```

- 全件導入する場合は --skill implement-feature --skill fix-bug --skill create-github-issue --skill explain-implementation を指定する．指定を省くとClaude側でプラグインとして導入される場合がある．
- 個別削除は apm.yml の skills から対象を除き apm install を実行する．最後の1件は命名規約を先に解除してから `apm uninstall tikuwabuoden/skill-architecture` で解除する．更新はタグを変更して apm install を実行する．
- apm.yml と apm.lock.yaml を管理し，生成されたSkillと apm_modules はコミットしない．既存の独自Skillを除外しないよう生成ディレクトリだけをignoreする．.gitignore と .gitattributes の差分も確認する．
- 新しい環境ではセッション開始前に apm install --frozen で復元し，内部参照に必要な apm_modules を保持する．クラウドの自動復元は別途設定が必要．
- 命名規約とHookは後述の既存手順で任意導入する．APMの動作確認は python tests/apm_smoke.py で一時ディレクトリ内で行える．

### APMで取得した命名規約を使う場合

Skillだけならこの設定は不要．命名規約には既存のインストーラーを使い，利用先の設定と既存Hookを引き継ぐ．APMのインストールや更新だけではHookを有効にしない．

利用先の `apm.yml` の `scripts` に必要な行を一度追加する．既存の定義は残す．以下はGitHubから標準の配置先に取得した場合の例．Python 3.10以上を使い，Windowsでは必要に応じて `python` を `py -3`，macOS・Linuxでは `python3` に置き換える．

```yaml
scripts:
  naming: python -B apm_modules/tikuwabuoden/skill-architecture/scripts/policy/install.py
  naming-hooks: python -B apm_modules/tikuwabuoden/skill-architecture/scripts/policy/install.py --agent-hook claude --agent-hook codex
  naming-remove: python -B apm_modules/tikuwabuoden/skill-architecture/scripts/policy/install.py --uninstall
```

| 操作 | Windows・macOS・Linux共通 |
| --- | --- |
| 命名規約・commit-msg・CIを導入 | `apm run naming` |
| Agent Hookも導入 | `apm run naming-hooks`．片方だけなら不要な `--agent-hook 名前` を設定から外して実行 |
| 更新 | パッケージ更新後に導入時のコマンドを再実行 |
| 解除 | `apm run naming-remove` の成功後にパッケージを解除し，追加したscriptsだけを取り除く |

CodexのHookは初回の信頼確認が必要．設定からオプションを省いても導入済みHookは解除されない．構成を減らす場合は解除後に再導入する．旧版で `--git-path hooks` という名前のディレクトリが作成された場合は，旧版で解除してから更新する．

配布元のテストは `python tests/apm_policy_smoke.py` で実行する．一時リポジトリでローカル配布を検証するため，リモート配布や実際のエージェント起動は含まない．

## Skillの導入（従来のリンク方式）

Skillは特定のAIエージェントに限定せず再利用することを目指しています。以下は、現在用意しているCodex向けの導入手順です。他のエージェントで利用する場合は、そのエージェントのSkill探索先と内部Skillの読み込み方法に合わせて導入してください。

このリポジトリをローカルにcloneし、そのルートで次を実行します。Workflowをユーザー共通の `~/.agents/skills` へリンクし、複数の開発リポジトリから利用できるようにします。

Windows:

```powershell
./scripts/install-workflows.ps1
```

macOS / Linux:

```sh
./scripts/install-workflows.sh
```

CodexのSkill探索対象へ登録するのは、実行入口となるWorkflowだけです。CapabilityとAdapterは、Workflowがリンク先のリポジトリから読み込みます。導入後もcloneしたリポジトリは保持してください。

リンク先を変える場合は、Windowsでは `-Destination`、macOS / Linuxでは `--destination` を指定します。インストール後にSkillが表示されない場合はCodexを再起動し、`/skills`で確認してください。

導入後は作業対象のリポジトリをCodexで開き、機能追加には `implement-feature`、不具合修正には `fix-bug` など、目的に合うWorkflowを使います。

Skillの更新はclone先の更新で反映されます。Workflowが追加された場合は、インストールスクリプトを再実行してリンクを追加してください。

### 導入の解除

このリポジトリのルートで次を実行すると、作成したリンクを削除します。他のSkillや通常のディレクトリは削除しません。導入時にリンク先を指定した場合は、解除時にも同じリンク先を指定してください。

```powershell
./scripts/install-workflows.ps1 -Uninstall
```

```sh
./scripts/install-workflows.sh --uninstall
```

## Skillの設計

共通の処理を再利用し、利用するツールとの接続を分けて管理するため、Skillを次の3種類に分けます。

- **Workflow**: 複数のSkillを組み合わせ、ユースケース全体を進める
- **Capability**: 調査、変換、生成、検証などの再利用可能な能力を提供する
- **Adapter**: 外部ツールやサービスなど、具体的な技術との接続を扱う

たとえばIssue作成では、CapabilityがIssueの内容を組み立て、AdapterがGitHub CLIでIssueを作成します。Workflowは、それらをどの順序で実行し、どこで承認を求めるかを管理します。

詳しい責務と依存ルールは [ARCHITECTURE.md](ARCHITECTURE.md) を参照してください。

## リポジトリ構成

```text
.
|-- README.md
|-- ARCHITECTURE.md
|-- AGENTS.md
|-- policy/               # 共通命名規約と利用先設定
|-- scripts/              # 導入・命名規約の生成と検証
|-- tests/                # 命名規約のテスト
`-- skills/
    |-- workflows/        # ユーザー向けの実行入口
    |-- capabilities/     # 再利用する内部の判断・作業
    `-- adapters/         # 外部ツールやサービスとの接続
```

各Skillの定義は、そのディレクトリの `SKILL.md` にあります。必要に応じてスクリプト、テンプレート、テストも同じディレクトリに置きます。Skillを追加・変更する際は、先に [ARCHITECTURE.md](ARCHITECTURE.md) を確認してください。

## 提供するSkill

### Workflow

- `create-github-issue`: 読み取り、Issue本文の生成、重複確認、明示承認を経てGitHub Issueを1件作成する
- `implement-feature`: 要求の具体化から実装と検証まで、機能追加の一連の作業を進める
- `fix-bug`: 不具合の再現と原因調査から修正、回帰検証までを進める
- `explain-implementation`: 既存コードを調査し、現在の仕組みと処理の流れを根拠付きで説明する

### Capability

- `draft-issue`: ユーザーの意図、根拠、リポジトリ規約から開発Issueの型付きデータを作る
- `analyze-codebase`: 実装経路、制約、既存パターン、関連テストを調査する
- `assess-change-impact`: コード変更がインターフェース、データ、設定、テスト、文書、運用へ与える影響を調査する
- `plan-code-change`: 要求と調査結果から、実装方針、機能単位の実施順、検証方法を決める
- `render-markdown`: JSONを指定されたスキーマで検証し、テンプレートから再現可能なMarkdownを生成する
- `implement-code-change`: 合意済みの方針に基づいて、コード、テスト、文書へ変更を適用する
- `verify-code-change`: 実装結果について、要求の充足、意図しない差分、回帰の有無を検証する

### Adapter

- `github-issues-gh`: インストール済みGitHub CLIでリポジトリ、ラベル、Issue候補を読み取り、承認済みのIssueを1件作成する
- `render-archify-diagram`: 仕様JSONをインストール済みのArchify CLIでHTML図へ変換し、成果物と診断を返す

Archify本体はこのリポジトリに同梱しません。

## 共通命名規約の導入

共通の命名規約設定と利用先設定を分離し、設定からコミット件名・PRタイトル・ブランチ名の規約文書を生成します。設定方法と生成手順は[policy/README.md](policy/README.md)、このリポジトリ向けの生成文書は[policy/NAMING.md](policy/NAMING.md)を参照してください。

Python 3.10以上が必要です。利用先リポジトリのルートで次を実行します。

macOS / Linux:

```sh
sh ../skill-architecture/scripts/install-policy.sh --project .
```

Windows:

```powershell
../skill-architecture/scripts/install-policy.ps1 -Project .
```

パスはこのリポジトリをcloneした場所に合わせてください。既定ではGitの`commit-msg` hook、共通設定、利用先設定例、生成文書、PRのCIを導入し、`AGENTS.md`へ生成文書の参照を追加します。利用先のscope設定は`policy/local.json`で編集します。共通設定の変更を取り込む場合は、clone先を更新してinstallを再実行します。利用先の設定と既存hookは引き継ぎます。

Claude CodeとCodexの`PreToolUse` hookは任意です。ポリシーに関わるBashコマンドを実行前に同じ判定ロジックで検証・補完します。

```sh
sh ../skill-architecture/scripts/install-policy.sh --project . --agent-hook claude
sh ../skill-architecture/scripts/install-policy.sh --project . --agent-hook codex
sh ../skill-architecture/scripts/install-policy.sh --project . --agent-hook claude --agent-hook codex
```

```powershell
../skill-architecture/scripts/install-policy.ps1 -Project . -ClaudeHook
../skill-architecture/scripts/install-policy.ps1 -Project . -CodexHook
../skill-architecture/scripts/install-policy.ps1 -Project . -ClaudeHook -CodexHook
```

Codexのproject hookは初回に信頼確認が必要です。Codexで`/hooks`を開き、導入した命名規約hookを確認して信頼してください。

解除時は利用先リポジトリで`--uninstall`または`-Uninstall`を付けます。導入したmanagedファイルを利用先で編集した場合は、それを保持して解除を止めます。ファイルを退避してから解除してください。GitHubの必須チェック設定は別途管理者が設定します。

## 中間JSONの扱いと図解の制約

Skill間の受け渡しや文書・図の変換に使う中間JSONは、一時ファイルも含めディスクへ保存しません。メモリ上で保持し、コマンドにはUTF-8の標準入力で渡します。MarkdownやHTMLなどの成果物は保存できます。既存のSchemaや設定、固定のテスト資産、依頼された実装の一部となるJSONファイルはこの制約の対象外です。

`render-markdown`のデータ入力は`--data -`のみ対応します。従来のJSONファイル入力は使用できません。

`render-archify-diagram`は、標準入力に対応し、内部でも中間JSONを保存しないArchifyだけを使用します。現在確認しているArchifyはファイル入力と内部の仕様JSONコピーが必要なため、HTML図解を生成できません。`explain-implementation`はその理由と文章説明を返し、図解が必須の場合は未完了として報告します。
