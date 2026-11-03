# 検証2: 共通参照＋個別インストール（案B）

Issue: https://github.com/tikuwabuoden/skill-architecture/issues/6

調査の前提: [Issue #7の追加調査](https://github.com/tikuwabuoden/skill-architecture/issues/7#issuecomment-6598627605)

実施日: 2026-11-03 / ブランチ: `test/6-apm-validation`

## 目的

`--skill`でWorkflow Aだけを公開した場合にも、共通Capability・Adapterを
パッケージ内にすべて保持できるか、Aから参照できるかを実測する。
選択しなかったWorkflow Bと内部定義がCodexの独立したSkillにならないことも確認する。

## 環境

- Windows x64、検証スクリプト: Python 3.12.4
- APM 0.35.0、CPython 3.12.15のvenv。検証1のCLIを変更せず再利用
- 公式APMソースのコミット: `2920043258932f0f67e6f01df7b9047eb42f358c`
  （実行前にコミットとソースの未変更を確認）
- Codex CLI 0.166.0。app-serverの`skills/list`で実際の認識結果を取得
- APMターゲット: `codex`、ローカルパッケージ、プロジェクトへの新規導入
- 成功した実行: `.runtime/run-2/`。端末出力は[observed.txt](observed.txt)に保存
  （検証2の絶対パスを`<validation-2>`へ置換し、行末空白を除去）

APMのconsumer・元パッケージの作業コピー・キャッシュ・設定・ロック・レシートは
検証2の`.runtime/`内に隔離した。子プロセスだけの`USERPROFILE`、`APM_HOME`、
`APM_CACHE_DIR`を設定し、ユーザー本来のAPM設定やSkill配置先は変更していない。
検証1はコードも結果も変更せず、読み取り専用の`list_skills.py`を再利用した。
Codexの一覧取得は検証1と同じ通常プロファイルで行い、状態DB・ログの通常更新は伴う。
Skill設定の書き換え、モデルのターン実行はしていない。

## 最小構成

検証1で成功した`.claude-plugin/plugin.json`のWorkflow列挙方式を使用する。
Workflowの参照は成功したMarkdownリンクに統一した。

```text
package/
  .claude-plugin/plugin.json       # 公開可能なWorkflow A・Bだけを列挙
  skills/
    workflows/
      apm-check-alpha/SKILL.md     # A: 共通の2定義を参照
      apm-check-beta/SKILL.md      # B: 共通の2定義とB専用の2定義を参照
    capabilities/
      apm-check-text/SKILL.md      # 共通
      apm-check-length/SKILL.md    # B専用、Aからは未参照
    adapters/
      apm-check-file/SKILL.md      # 共通
      apm-check-directory/SKILL.md # B専用、Aからは未参照
```

共通Capability・Adapterの内容は検証1と同一。B専用定義を1つずつ追加し、
「Aから未参照の内部定義も保持する」という案Bの性質を確かめた。
依存は各WorkflowからCapability・Adapterへのみ。内部定義から他のSkillへの依存は
なく、禁止方向・循環はない。順序・停止条件・結果の受け渡しはWorkflowに置いた。

## 手順

1. 検証1のコードと結果、Issue #7の案B、設計・命名規約を確認する。
2. 上記パッケージを、新規consumerの`package/`へコピーする。
3. consumerの`apm.yml`には最初は名前・バージョン・`targets: [codex]`だけを書く。
4. consumerで次を実行する。

   ```powershell
   apm install ./package --target codex --skill apm-check-alpha
   ```

5. APMの終了コードとファイル一覧を記録し、探索先がAの1定義だけであることを確認する。
6. 元パッケージと導入済みパッケージのCapability・Adapterについて、全ファイルの
   相対パス集合とバイト列を比較する。共通定義とB専用定義の両方を対象にする。
7. 導入されたAのMarkdownリンクを解決し、導入済みパッケージ内の共通定義を
   実際にUTF-8で読み取れるか確認する。元パッケージへの参照では合格にしない。
8. consumerをcwdにしてCodex app-serverへ`initialize`、`initialized`、
   `skills/list`（`forceReload: true`）を送る。応答はメモリ内で処理し、検証用の
   `apm-check-`名だけを端末に出力する。個人の他のSkillの内容は記録しない。

`run.py`はAPM・Codexの失敗を含む端末出力を各実行の`observed.txt`へ残し、
配置・全内部ファイル・参照・認識のチェックがすべて成功した場合だけ0で終了する。
APMが管理用に作成するJSONはパッケージ管理メタデータであり、Skill間の受け渡しに
使う中間JSONは生成・保存していない。

## 期待結果と実際の結果

| 確認項目・期待結果 | 実測結果 | 判定 |
|---|---|---|
| APMが正常終了する | 終了コード0、1 Skillを公開 | 成功 |
| AだけがCodexに認識される | `apm-check-alpha scope=repo enabled=True` | 成功 |
| Bが公開・認識されない | 探索先にBなし、Codexの一覧にもBなし | 成功 |
| Capability・Adapterをすべて保持する | 各2定義、計4ファイルの集合・バイト列が元と一致 | 成功 |
| Aから共通定義を参照できる | 2リンクとも導入済みパッケージ内へ解決し読み取り成功 | 成功 |
| 内部定義が独立したSkillにならない | 探索先に内部定義なし、Codexの一覧にも4定義すべてなし | 成功 |

### 実際の配置

```text
consumer/
  .agents/skills/
    apm-check-alpha/SKILL.md       # ここにはAだけ
  apm.yml
  apm.lock.yaml
  apm_modules/_local/package/
    .claude-plugin/plugin.json
    apm.yml                       # APMが正規化時に生成
    .apm/
      .plugin-skill-sources.json
      skills/
        apm-check-alpha/SKILL.md
        apm-check-beta/SKILL.md
    skills/
      workflows/
        apm-check-alpha/SKILL.md
        apm-check-beta/SKILL.md
      capabilities/
        apm-check-text/SKILL.md
        apm-check-length/SKILL.md
      adapters/
        apm-check-file/SKILL.md
        apm-check-directory/SKILL.md
```

**Bのファイルはパッケージ内部には残るが、公開先に配置されず、Codexにも認識されない。**
`--skill`は、この実行ではパッケージ内部をAの依存だけに削減する動作ではなかった。
B専用Capability・Adapterも残っていたことを内容比較で確認した。

APMが利用先manifestへ保存した選択:

```yaml
dependencies:
  apm:
    - path: ./package
      skills:
        - apm-check-alpha
```

lockfileにも`skill_subset: [apm-check-alpha]`が記録され、`deployed_files`はAの
ディレクトリと`SKILL.md`だけだった。再実行による選択の再現は今回は検証していない。

Aの導入先で実測したリンク:

```text
../../../apm_modules/_local/package/skills/capabilities/apm-check-text/SKILL.md
../../../apm_modules/_local/package/skills/adapters/apm-check-file/SKILL.md
```

両方とも`consumer/apm_modules/_local/package/`内のファイルに解決し、読み取り成功。
元の`consumer/package/`にあるファイルを読んだ結果ではない。

Codexの応答から抽出した結果:

```text
METHOD: skills/list forceReload=true
apm-check-alpha scope=repo enabled=True
  <consumer>/.agents/skills/apm-check-alpha/SKILL.md
fixture_names=apm-check-alpha
errors=[]
```

### 失敗した試行・実行時の注意

- `run-1`: 通常サンドボックスでAPMの終了を120秒待ったがタイムアウトし、
  スクリプトは1で終了した。Aの配置とリンク補正は見えたが、完了結果とは扱っていない。
  タイムアウトの根本原因は特定していない。失敗ログは`.runtime/run-1/observed.txt`に残した。
- `run-2`: 同じ隔離方式・入力を使い、新規作業領域で許可された権限に切り替えて実行。
  APMは約1.8秒で正常終了し、Codex照会と全6チェックも成功した。
- APMは検証1と同じ組織ポリシー用`.github-private`の警告を出した。
  組織ポリシーの適用は今回の検証範囲に含めていない。
- タイムアウト後の残存プロセスを確認し、APM・Pythonのプロセスは残っていなかった。
- 6つのSkill定義は`python -X utf8`で`quick_validate.py`の検査をすべて通過した。
  追加参照の依存方向と循環なし、ブランチ名・コミット件名の規約も確認した。

## 再現方法（Windows PowerShell）

検証1で準備した、上記固定コミットのAPM環境をそのまま利用する。
その環境がなければ[検証1の再現方法](../validation-1/RESULTS.md)に従って準備する。

```powershell
python tests/apm/validation-2/run.py --apm tests/apm/validation-1/.runtime/venv/Scripts/apm.exe --codex <native-codex.exeのパス> --run-name reproduce-1
```

実行名は未使用のものを指定する。既存の実行ディレクトリは上書きしない。
APM実行に必要な権限と、Codexの通常プロファイルの状態DBに必要な権限を確保する。
APMのソース版は固定しているが、Python依存の完全なロックはしていない。

## 検証1との比較・結論

| 項目 | 検証1: 共通参照＋一括 | 検証2: 共通参照＋個別（案B） |
|---|---|---|
| 公開方法 | メタデータに列挙したA・Bを公開 | 同じ列挙方式で`--skill A`を指定 |
| Codexが認識したWorkflow | A・B | Aのみ |
| 共通Capability・Adapter | パッケージ内部に保持 | パッケージ内部に保持 |
| Aが使わない内部定義 | 専用定義を置いた確認はしていない | B専用定義も内容不変で保持 |
| Workflowからの参照 | Markdownリンクなら成立 | Markdownリンクで成立 |
| 内部定義の独立認識 | なし | なし |

**共通参照方式は、検証した環境では一括・個別の両方に採用可能。**
案Bでは不要な内部定義も含めて取得するため、内部依存を選別する配布ビルドを作らずに
Workflowの公開だけを絞れることが実測できた。各Workflowへ共通定義をコピーする必要もない。
2つの検証は同じ配布方式を使ったが、検証2にはB専用定義を追加している。

採用する場合に必要な変更は次のとおり（今回は実施していない）。

1. 配布メタデータで`skills/workflows/`の公開対象だけを列挙する。
   今回確認できたのは`.claude-plugin/plugin.json`方式。
2. Workflowから内部定義への参照を、パッケージ内の実在ファイルを指す相対Markdown
   リンクにする。バッククォート内の相対パスは検証1で補正されなかった。
3. 3層の内部ファイルをパッケージ本体に保持し、実行時にも`apm_modules`を残す。
   公開されたWorkflowのディレクトリだけでは参照先を含まない。
4. 利用手順に、一括導入と`--skill <Workflow名>`による個別導入の使い分けを記載する。
   現行インストーラーと併用するか、どこまで置き換えるかは別途判断する。

これはSkill配布の構成が成立するという判断であり、Issue #6全体の採用決定・完了を
意味しない。リモート取得、macOS/Linux、global導入、更新・解除、既存設定・フックの保護、
実際のエージェントによるWorkflow実行は未検証。検証2で停止し、本番実装には進まない。

## Issue #6への投稿用要約案（未投稿）

> APMの共通参照方式について検証1・2を実施しました。
> Workflowだけを配布メタデータに列挙し、内部定義への参照を相対Markdownリンクにすると、
> 一括導入ではA・B、`--skill A`による個別導入ではAだけがCodexに認識されました。
> 個別導入でも、共通定義に加えてB専用のCapability・Adapterまで内容不変で保持され、
> Aから共通定義を読み取れました。内部定義は独立したSkillとして認識されませんでした。
> この範囲では案Bを含む共通参照方式は採用可能です。採用時にはWorkflowを列挙する
> 配布メタデータ、内部参照のMarkdownリンク化、APM向け利用手順が必要です。
> 確認環境はWindows・APM 0.35.0・Codex 0.166.0・ローカルパッケージの初回導入です。
> リモート配布・他OS・更新解除・フック保護等は未検証で、本番実装は変更していません。
>
> 詳細: `tests/apm/validation-1/RESULTS.md`、`tests/apm/validation-2/RESULTS.md`
