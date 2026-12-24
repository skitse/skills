# 文章登记

核对日期：2026-12-24。日期取自页面或官方索引。

每篇都有一份详细笔记，点编号打开。笔记是用我们自己的话写的，讲清问题、做法、怎么照着做、数字的条件和原文没说的。原文全文版权归作者，不放进仓库；想对照原文，运行 `python3 scripts/originals.py`，它把全部文章抓到本机的 `originals/`。

2026-12-24 全部对照原文重读过一遍。例外是 O2，正文逐字读完，重复的多语言示例代码只看了结构。

## Anthropic

| 编号 | 日期 | 文章 | 针对的模型 |
|---|---|---|---|
| [C1](notes/C1.md) | 2026-12-21 | [Getting the most out of Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/) | Opus 5.6 |
| [C2](notes/C2.md) | 2026-12-16 | [Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/) | 没点名，提到 Opus 5.5 |
| [C3](notes/C3.md) | 2026-12-08 | [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) | Opus 5 起、Fable 5 系列 |
| [C4](notes/C4.md) | 2026-12-17 | [How teams evaluate new models](https://claude.com/resources/articles/how-teams-evaluate-new-models) | Opus 5、5.5 |
| [C5](notes/C5.md) | 2026-12-08 | [Our PRs doubled every 45 days](https://claude.dev/blog/our-prs-doubled-every-45-days/) | 没点名 |
| [C6](notes/C6.md) | 2026-11-16 | [How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/) | 没点名 |
| [C7](notes/C7.md) | 2026-11-09 | [Safely scaling multi-agent teams with Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/) | Fable 5.2 早期版 |
| [C8](notes/C8.md) | 2026-11-09 | [Which Claude model should you build with?](https://claude.dev/blog/which-claude-model-should-you-build-with/) | 5.5 一代、Fable 5.2 |
| [C9](notes/C9.md) | 2026-09-25 | [Spending your effort](https://claude.dev/blog/spending-your-effort/) | Opus 5.5、Fable 5.1 |
| [C10](notes/C10.md) | 2026-10-22 | [When to fold subagents into your main agent loop](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop) | Opus 4.5 起 |
| [C11](notes/C11.md) | 2026-07-24 | [The new rules of context engineering](https://claude.dev/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models/) | Opus 5、Fable 5 |
| [C12](notes/C12.md) | 2026-06-03 | [How we use skills](https://claude.dev/blog/lessons-from-building-claude-code-how-we-use-skills/) | 没点名 |
| [C13](notes/C13.md) | 2026-06-02 | [Dynamic workflows in Claude Code](https://claude.dev/blog/a-harness-for-every-task-dynamic-workflows-in-claude-code/) | Opus 4.8 |
| [C14](notes/C14.md) | 2026-10-08 | [Building effective agent automations](https://claude.dev/blog/building-effective-agent-automations/) | 没点名，示例用 Sonnet 5.5 |
| [C15](notes/C15.md) | 2025-11-26 | [Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) | Opus 4.5，已超过一年 |
| [C16](notes/C16.md) | 2026-11-13 | [Building always-on agents](https://claude.com/resources/articles/building-always-on-agents) | 没点名，成本例子提到 Opus 5.5 |
| [C17](notes/C17.md) | 2026-11-06 | [The components of agent memory](https://www.anthropic.com/research/components-of-agent-memory) | Sonnet 3.7 到 Opus 5.5、Fable 5 |
| [C18](notes/C18.md) | 2026-09-28 | [Automating eval design and hillclimbing](https://claude.dev/blog/automating-eval-design-and-hillclimbing/) | 案例用 Opus 4.8、5.5、Sonnet 5 |
| [C19](notes/C19.md) | 2026-03-24 | [Harness design for long-running application development](https://www.anthropic.com/research/harness-design-long-running-apps) | Opus 4.5、4.6 |
| [C20](notes/C20.md) | 2026-11-24 | [After you open a PR](https://claude.dev/blog/the-work-after-you-open-a-pr/) | 没点名 |
| [C21](notes/C21.md) | 2026-10-15 | [How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/) | 没点名 |
| [C22](notes/C22.md) | 2026-09-25 | [What a task costs on Opus 5.5](https://claude.dev/blog/what-a-task-costs-on-opus-5-5/) | Opus 5.5 |
| [C23](notes/C23.md) | 2026-09-23 | [How we made claude.ai 3x faster](https://claude.dev/blog/how-we-made-claude-ai-faster/) | 内部研究模型，约相当于 Opus 5.5 |
| [C24](notes/C24.md) | 2026-05-20 | [HTML instead of Markdown](https://claude.dev/blog/using-claude-code-the-unreasonable-effectiveness-of-html/) | 没点名，提到 Opus 4.7 |

C15 超过一年仍在手册里：列全再做、接班先跑一遍基本功能，都还说得通；完成要有证据，C6 和 O9 后来又说过。它的"一次一条功能"已经作废，见 `superseded.md`。

## OpenAI

| 编号 | 日期 | 文章 | 针对的模型 |
|---|---|---|---|
| [O1](notes/O1.md) | 页面没写 | [GPT-6.3 Astra 使用指南](https://developers.openai.com/api/docs/guides/latest-model/gpt-6.3-astra) | GPT-6.3 Astra |
| [O2](notes/O2.md) | 2026-11-20 | [Time awareness and async input](https://developers.openai.com/blog/time-awareness-and-async-input-for-personal-agents) | GPT-6.3 Astra |
| [O3](notes/O3.md) | 2026-11-12 | [Securing persistent agents](https://developers.openai.com/blog/securing-persistent-agents-like-openclaw-at-openai) | 没点名 |
| [O4](notes/O4.md) | 2026-10-14 | [Maintaining software with the GPT-6 family](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family) | GPT-6 Astra、6.1 Sol |
| [O5](notes/O5.md) | 2026-09-11 | [Rethinking skills and prompts for GPT-6 Astra](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra) | GPT-6 Astra |
| [O6](notes/O6.md) | 2026-08-25 | [Automating repetitive work with Codex](https://developers.openai.com/blog/automating-repetitive-work-at-openai-with-codex) | 没点名 |
| [O9](notes/O9.md) | 2026-05-09，后来改过 | [Using Goals in Codex](https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex) | 没限定，现存正文推荐 GPT-6.3 Astra |
| [O11](notes/O11.md) | 2026-02-23 | [Run long horizon tasks with Codex](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex) | GPT-5.3-Codex |
| [O12](notes/O12.md) | 2026-02-11 | [Shell + Skills + Compaction](https://developers.openai.com/blog/skills-shell-tips) | 没点名 |
| [O13](notes/O13.md) | 2026-01-22 | [Testing agent skills with evals](https://developers.openai.com/blog/eval-skills) | 没点名 |
| [O14](notes/O14.md) | 2026-11-24 | [Production monitoring with Codex](https://developers.openai.com/blog/production-monitoring-with-codex) | 没点名 |
| [O15](notes/O15.md) | 2026-07-20 | [Custom code review rules](https://developers.openai.com/blog/custom-code-review-rules-for-codex) | 没点名 |

O11 到 O13 接近一年，按"值得试"对待。

## 读过但没进手册

- 2026-08-03 [Iterating development workflows with Codex](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex)：每个阶段都由人批准、五道单独批准，适合团队流程，和现在放权的方向相反。
- 2026-05-12 [Agent improvement loop](https://developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop)：绑定具体工具，通用的部分 C18 说得更好。

## 现成的同类项目（2026-12-23 查）

- [buidangminh23/claude-dev-skill](https://github.com/buidangminh23/claude-dev-skill)（7d406af，MIT，5★）：每小时检查 claude.dev 并自动改写笔记，只有 Anthropic 一家。学了"跟踪官方索引"的思路。
- [CitizenEldon/prompting-guides](https://github.com/CitizenEldon/prompting-guides)（408a2cd，MIT，0★）：逐字镜像十几家的提示词指南。要看原文时可用；它不判断新旧。
- [alepar/prompting-guide-roast](https://github.com/alepar/prompting-guide-roast)（bda4280，MIT，0★）：按读者是哪个模型来审提示词，要开一批 agent。
- [danilods/matilha-harness-pack](https://github.com/danilods/matilha-harness-pack)（b691425，MIT，0★）：22 个 skill，两家都有，2026-05 之后没更新，正好是旧经验没清的例子。

自己加的：两家合在一起、按针对的模型排新旧、"已经改口"的对照表、更新时改旧条目而不追加。没有做过有无本 skill 的对比。
