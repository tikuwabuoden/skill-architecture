---
name: apm-check-beta
description: APM検証1専用の別入口。Alphaと同じ内部定義を共有する。
---

# APM Check Beta

このファイルの実体ディレクトリを基準に、共通Capability
`../../capabilities/apm-check-text/SKILL.md` と共通Adapter
`../../adapters/apm-check-file/SKILL.md` を読む。読めなければパスを報告して停止する。

比較用に同じ参照をMarkdownリンクでも示す。
[apm-check-text](../../capabilities/apm-check-text/SKILL.md) と
[apm-check-file](../../adapters/apm-check-file/SKILL.md)。

Adapterで取得した文字列をCapabilityへ渡し、返された判定を報告する。
内部定義を独立したSkillとして起動しない。
