# skills

skitse 自己写的 agent skill。一个 skill 一个目录，放在 `skills/` 下。

| Skill | 用途 |
|---|---|
| [harness-unhobbling](skills/harness-unhobbling/SKILL.md) | 设计或审视 agent harness（系统提示、工具和 MCP、skill、子 agent、预算和超时）时，判断哪些结构该拆、哪些护栏该留。依据 Anthropic《Unhobbling agent harnesses》（2026-12-08），以及官方 skill-creator 和《Skill authoring best practices》里写 skill 的要求。 |
| [macos-beta-app-store-release](skills/macos-beta-app-store-release/SKILL.md) | 在 beta 版 macOS 上打包、校验、上传 iOS App Store 构建，处理只由 `BuildMachineOSBuild` 引起的 ITMS-90111。 |
| [strategic-engineering](skills/strategic-engineering/SKILL.md) | 战略式工程：按成熟专业软件的标准设计、规划、写代码，不写“能跑就行”的玩具代码。先查专业做法（附出处），从问题归纳缺失的机制、按层建，概念完整，按十倍规模设计，用最好的引擎；全面检查有覆盖表和停止标准。 |

## 安装

用 CC Switch：在仓库列表里加 `skitse/skills`（分支 `main`），再按 agent 打开需要的 skill。

不用 CC Switch 时，把 `skills/<名字>` 目录复制或链接到对应 agent 的 skill 目录，例如 Claude Code 的 `~/.claude/skills/`、Codex 的 `~/.codex/skills/`。

## 另外维护的

[bu-dai-biao](https://github.com/skitse/bu-dai-biao)：针对模型的中文去 AI 味，内容多，单独一个仓库。

## 许可

MIT，见 `LICENSE`。harness-unhobbling 转述了 Anthropic 的文章，strategic-engineering 转述了 Ousterhout、Brooks 的书和几个开源项目的做法，出处都写在各自的 `references/source-notes.md`。
