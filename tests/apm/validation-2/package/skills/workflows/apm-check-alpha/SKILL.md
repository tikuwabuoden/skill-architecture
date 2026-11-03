---
name: apm-check-alpha
description: APM検証2のWorkflow A。共通の内部定義を読み、結果を報告する。
---

# APM Check Alpha

このファイルの実体ディレクトリを基準に、共通Capability
[apm-check-text](../../capabilities/apm-check-text/SKILL.md) と共通Adapter
[apm-check-file](../../adapters/apm-check-file/SKILL.md) を読む。
読めなければパスを報告して停止する。

Adapterで取得した文字列をCapabilityへ渡し、返された判定を報告する。
内部定義を独立したSkillとして起動しない。
