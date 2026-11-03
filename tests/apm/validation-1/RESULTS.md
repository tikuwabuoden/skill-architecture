# 検証1: Workflowの一括インストールと内部Skill参照

Issue: https://github.com/tikuwabuoden/skill-architecture/issues/6

実施日: 2026-11-03 / 作業ブランチ: `test/6-apm-validation`

## 目的

APMで複数のWorkflowを一括導入したとき、共通Capability・Adapterを参照でき、
内部定義が独立したSkillとして認識されないか確認する。
既存のSkill、インストーラー、命名設定は変更しない。

## 環境・固定した入力

- Windows x64、検証スクリプト: Python 3.12.4
- APM: 0.35.0、実行環境: CPython 3.12.15の専用venv
- 公式ソース: https://github.com/microsoft/apm
- ソースコミット: `2920043258932f0f67e6f01df7b9047eb42f358c`
- Codex CLI: 0.166.0、確認方法: app-serverの`skills/list`（`forceReload: true`）
- APMのインストール先ターゲット: `codex`、ローカルパッケージ依存
- 成功した実行の作業領域: `.runtime/run-3/`（Git対象外）

APMは公式ソースを変更せずvenvへインストールした。CLI、キャッシュ、パッケージ、
consumer、APMのユーザー設定・ロック・レシートは検証ディレクトリへ隔離した。
子プロセスの`USERPROFILE`と`APM_HOME`を専用領域へ向けている。
Codexの一覧取得は通常のユーザー設定で行ったため、通常の状態DB・ログの初期化は伴う。
モデルのターン実行、Skill設定変更、Issueコメント投稿は行っていない。

## 最小パッケージ

```text
package/
  apm.yml
  skills/
    workflows/
      apm-check-alpha/SKILL.md
      apm-check-beta/SKILL.md
    capabilities/apm-check-text/SKILL.md
    adapters/apm-check-file/SKILL.md
```

2つのWorkflowは同じ内部定義を参照する。既存Workflowと同じバッククォート内の
相対パスと、比較用のMarkdownリンクを両方記載した。
依存は各Workflow → Capability、各Workflow → Adapterだけ。
Capability → Adapter、Capability同士、Workflow同士、Adapterからの依存はなく、
循環もない。順序・停止条件・結果の受け渡しはWorkflowに置いた。

## 手順

検証1の中で、同じ4つの定義に対する2種類の配布方法を確認した。
更新・解除・他OSなどの次の検証項目には進んでいない。

1. `package/`を新規consumer内の`package/`へコピーする（nativeケース）。
2. 別の新規consumerにも同じ定義をコピーし、配布メタデータだけを
   `apm.yml`から`.claude-plugin/plugin.json`へ置き換える（mapped-pluginケース）。
   ルートの[plugin.json](plugin.json)で`skills/workflows/`配下の2つだけを列挙する。
   これは検証用の配布形式であり、本番への採用決定ではない。
3. 各consumerに次の固定manifestを作る。

   ```yaml
   name: apm-validation-consumer
   version: 0.0.1
   targets: [codex]
   dependencies:
     apm:
       - path: ./package
   ```

4. 各consumerで`apm install --target codex`を1回実行する。
5. ファイル一覧、コピー／リンクの種別、各参照の解決先・存在・読み取りを確認する。
6. mapped-pluginのconsumerをcwdとしてCodex app-serverへ`initialize`、
   `initialized`、`skills/list`を順に送る。応答JSONはメモリ内だけで処理し、
   検証用の4つの名前の認識結果とエラーを確認する。

## 期待結果

- 1回のインストールで2つのWorkflowが探索先に配置される。
- どちらのWorkflowからも同一のCapability・Adapterを読み取れる。
- Capability・Adapterは探索先へ公開されず、Codexの一覧にも現れない。
- 既存構成を無変更で使えるか、配布設定・参照記法の調整が必要か判別できる。

## 実際の結果

| 確認対象 | native | mapped-plugin |
|---|---|---|
| APM終了コード | 0 | 0 |
| Workflowの公開 | 0件、期待未達 | 2件、成功 |
| 共通内部定義の保存 | `apm_modules/_local/package/skills/`内に保持 | 同左 |
| バッククォート内の相対パス | Workflow未配置のため評価不能 | 4参照すべて存在せず、失敗 |
| Markdownリンク | Workflow未配置のため評価不能 | 4参照すべて存在・読取可能、成功 |
| 探索先の内部Skill | なし（Workflowもなし） | なし |
| Codexによる独立認識 | 一覧取得は未実施 | Workflow 2件のみ、内部Skillなし、エラーなし |

### native: 元の3層の配置だけでは公開されない

APMは`Installed 1 APM dependency`として正常終了したが、`.agents/skills/`には
Workflowを配置しなかった。4定義は`apm_modules/_local/package/skills/`にコピーされる。
APM終了コード0だけではWorkflowが利用可能になったと判断できない。

### mapped-plugin: Workflowの選択公開と共有参照は可能

APM出力:

```text
[+] ./package (local)
|-- Skill integrated -> .agents/skills/
|-- 2 skill(s) integrated -> .agents/skills/
Installed 1 APM dependency
```

重要な導入後の配置（consumer基準）:

```text
.agents/skills/
  apm-check-alpha/SKILL.md
  apm-check-beta/SKILL.md
apm_modules/_local/package/
  .claude-plugin/plugin.json
  apm.yml                         # APMによる正規化で生成
  .apm/
    .plugin-skill-sources.json     # APMの管理メタデータ
    skills/
      apm-check-alpha/SKILL.md
      apm-check-beta/SKILL.md
  skills/
    workflows/
      apm-check-alpha/SKILL.md
      apm-check-beta/SKILL.md
    capabilities/apm-check-text/SKILL.md
    adapters/apm-check-file/SKILL.md
```

両Workflowの公開先ディレクトリはsymlinkではなく通常のコピーだった。
元のツリーも保持されるが、公開先からの`../../`は元ツリーを指さない。

| 記法 | 公開先の`SKILL.md`に残ったパス | 解決結果 |
|---|---|---|
| バッククォート | `../../capabilities/apm-check-text/SKILL.md` | `.agents/capabilities/…`へ解決、存在しない |
| バッククォート | `../../adapters/apm-check-file/SKILL.md` | `.agents/adapters/…`へ解決、存在しない |
| Markdownリンク | `../../../apm_modules/_local/package/skills/capabilities/apm-check-text/SKILL.md` | 存在・読取可能 |
| Markdownリンク | `../../../apm_modules/_local/package/skills/adapters/apm-check-file/SKILL.md` | 存在・読取可能 |

この結果はAlpha・Betaの両方で同じだった。補正されたリンクは同じ共有ファイルへ
解決し、各Workflow内へCapability・Adapterを複製する必要はなかった。
両方の記法を載せた比較用fixtureなので、Workflow全体の実行成功を示すものではない。

Codexの実際の一覧取得結果（検証用の名前だけを抽出）:

```text
METHOD: skills/list forceReload=true
apm-check-alpha scope=repo enabled=True
  <consumer>/.agents/skills/apm-check-alpha/SKILL.md
apm-check-beta scope=repo enabled=True
  <consumer>/.agents/skills/apm-check-beta/SKILL.md
fixture_names=apm-check-alpha,apm-check-beta
errors=[]
```

`apm-check-text`、`apm-check-file`は一覧に含まれなかった。
`apm_modules`や元の`package/`に内部`SKILL.md`が存在していても、このconsumerで
独立したSkillとしては認識されなかった。他の個人Skillの一覧は記録していない。

### 実行時の失敗・注意事項

- 最初の公式Git取得とvenvへの依存取得は通常サンドボックスのネットワーク制限で失敗。
  許可された権限で取得し、公式ソースのコミットを上記の値に固定した。
- `run-1`: `APM_HOME`だけでは設定・ロックの場所を変更できず、両ケースとも
  ユーザー領域`.apm`へのアクセス拒否、終了コード1。パッケージ挙動は未評価。
- `run-2`: 子の`USERPROFILE`も検証領域へ向けたが、サンドボックス内では
  `.apm-lifecycle.lock`がアクセス拒否となり、両ケースとも終了コード1。
- `run-3`: 隔離したパスを保ったまま許可された権限で実行し、両ケースとも終了コード0。
- APMは組織ポリシー用`tikuwabuoden/.github-private`が見つからない／読み取り権限が
  ない旨を警告した。インストールは成功したが、組織ポリシー適用は検証していない。
- Codexの一覧取得も最初は状態DB初期化のアクセス拒否で失敗し、許可された権限で
  再実行して成功した。Skillを有効化・無効化するAPIは呼び出していない。

## 再現方法（Windows PowerShell）

リポジトリルートで実行する。既存の実行ディレクトリは再利用しない。

```powershell
git clone https://github.com/microsoft/apm.git tests/apm/validation-1/.runtime/apm-source
git -C tests/apm/validation-1/.runtime/apm-source checkout 2920043258932f0f67e6f01df7b9047eb42f358c
uv --cache-dir tests/apm/validation-1/.runtime/uv-cache venv --python 3.12.15 tests/apm/validation-1/.runtime/venv
uv --cache-dir tests/apm/validation-1/.runtime/uv-cache pip install --python tests/apm/validation-1/.runtime/venv/Scripts/python.exe ./tests/apm/validation-1/.runtime/apm-source
python tests/apm/validation-1/run.py --apm tests/apm/validation-1/.runtime/venv/Scripts/apm.exe --run-name reproduce-1
python tests/apm/validation-1/list_skills.py --codex <native-codex.exeのパス> --consumer tests/apm/validation-1/.runtime/reproduce-1/mapped-plugin/consumer
```

`run.py`は失敗も観測結果として出力する。スクリプト自体の終了コード0は要件の
全成功を意味しない。各ケースのAPM終了コード、参照結果、一覧の内容で判定する。
環境によりネットワークやファイルロック・状態DBへの権限が必要になる。
APMのソース版は固定しているが、Python依存の完全なロックはしていない。

## 判断・検証範囲

補助チェック: 4つのfixtureは`quick_validate.py`で有効と判定され、追加参照の
依存方向・循環なしを確認した。Windows既定のcp932ではvalidatorの読み込みが失敗したため、
`python -X utf8`で実行して4件とも成功した。2つの検証スクリプトの構文確認と、
ブランチ名・コミット件名のリポジトリ規約チェックも成功した。

**現状の配置と参照記法のままの移行は失敗。3層の責務と共有構成を維持できる条件は確認できた。**

検証したAPMでは、Workflowを列挙する配布メタデータと、補正対象のMarkdownリンクを
使えば、Workflowだけを公開し、共通Capability・Adapterを内部に保持して参照できる。
既存Workflowのバッククォート内パスは補正されないため、そのままでは利用できない。
採用判断や本番修正はしていない。

確認範囲はWindows・ローカル依存・プロジェクトへの初回導入・ファイル参照と
Codexの認識まで。リモート配布、global導入、macOS/Linux、更新・解除、フック保護、
実際のエージェントによるWorkflow実行は未検証。
ここで停止し、次の検証へは進まない。Issue #6へのコメントも未投稿。

参照した公式資料:

- [APMのパッケージ相対リンク](https://github.com/microsoft/apm/blob/2920043258932f0f67e6f01df7b9047eb42f358c/docs/src/content/docs/producer/package-relative-links.md)
- [APMのmanifest仕様](https://github.com/microsoft/apm/blob/2920043258932f0f67e6f01df7b9047eb42f358c/docs/src/content/docs/reference/manifest-schema.md)
- [Codex app-serverのSkill一覧取得](https://learn.chatgpt.com/docs/app-server#skills)
