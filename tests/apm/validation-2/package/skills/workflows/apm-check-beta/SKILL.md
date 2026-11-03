---
name: apm-check-beta
description: APM検証2のWorkflow B。共通定義とB専用の内部定義を利用する。
---

# APM Check Beta

このファイルの実体ディレクトリを基準に、次の内部定義を読む。
読めなければパスを報告して停止する。

- 共通Capability [apm-check-text](../../capabilities/apm-check-text/SKILL.md)
- 共通Adapter [apm-check-file](../../adapters/apm-check-file/SKILL.md)
- B専用Capability [apm-check-length](../../capabilities/apm-check-length/SKILL.md)
- B専用Adapter [apm-check-directory](../../adapters/apm-check-directory/SKILL.md)

共通Adapterで取得した文字列を両Capabilityへ渡す。B専用Adapterで指定ディレクトリの
ファイル名を取得し、判定・文字数・ファイル名をまとめて報告する。
内部定義を独立したSkillとして起動しない。
