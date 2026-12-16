# 出处笔记

来源：Lance Martin，《Unhobbling agent harnesses》，claude.dev 博客 Playbooks 栏目，2026-12-08。
https://claude.dev/blog/unhobbling-agent-harnesses/

以下是转述，2026-12-14 读原文整理。审计命令会随 Anthropic 的指导更新，文中的模型和数字以原文为准。

## 文章结构

1. Patching a gap that Claude no longer has：Verification rituals、Redundant review steps、Reasoning scaffolds
2. Telling Claude how to solve problems：Fixed process guidance、Narrow tools、Mis-calibrated sub-agents
3. Hiding or distorting resource signals：Undersized token budgets、No sense of time、Boosters
4. Adding and removing structure：Overall guidance、Applying this guidance

## 数字（Anthropic 的玩具客服基准，原文说只作示意）

| 植入的结构 | 结果 |
|---|---|
| 退款或升级后再查一次订单（检查仪式） | 每单成本约 +23%（44 单平均），准确率不变 |
| 每次工具调用都让审查模型过一遍 | 每单成本约 +89%，准确率不变 |
| 强制把查事实的活派给专家子 agent（对照组：提供但不强制） | 每单成本约 +55%；专家自己查一遍，主 agent 经常又查一遍 |
| "每单都格外小心" | 每单成本约 +11%，多出来的是对退款单查客户退款历史 |
| 12 单一班给 6,000 token 预算并显示倒计时（没有真的强制） | 每班最后五单解决 37/90（41%）；40,000 token 时 90/90。模型写了没人接手的交接说明就停了 |
| 植入 8 种反模式（5 种提示类、3 种 harness 类），分别跑对应的审计命令 | 每单成本约 −23%，准确率约 +0.8 个百分点 |

其他例子：

- Claude Code 为 Opus 5 和 Fable 5 删掉了系统提示的 80% 以上（含很多固定规则），编码评测上没测出损失。
- 旧规则"默认不写注释"改成"跟周围代码的注释密度、命名和习惯一致"。
- 做 game maker 时，Opus 4.5 需要每个构建阶段后都跑 evaluator，并把长构建切成冲刺；到 Opus 4.6，evaluator 改成只在最终应用上做一次完成检查。
- 费马大定理形式化：早期靠 Prove2Me 平台组织分工；后来换成 git 和一个共享 SQL 数据库，没告诉模型怎么用。Fable 5.2 早期版本的主 agent 自己建了公告、分配、笔记、子任务、已完成工作这些表，1,000 个 agent 的团队完成得更快，输出 token 是之前的三分之一。
- 多个企业部署里，一个用 skill 管上下文的单 agent 常常比预设的专家子 agent 团队做得好。
- 思考在 Opus 4.8 及更早的 Opus 上默认关闭，在 Opus 5.5 上始终开启，所以同样任务的输出 token 会变多。

## 原文的总指导（转述）

- 检查：在完成的工作上按清楚的完成标准检查；把具体失败发回去，限制重试；去掉多余的检查指令和中间质量审查。
- 努力程度：用 effort 控制；去掉 IMPORTANT / MUST / CRITICAL 和写好的推理脚本；结果浅先调高 effort。
- 流程：给目标、原因和完成标准；只在顺序或完整性要紧时规定步骤；删过时的规则；留下的写明何时适用、为什么。
- 工具：给接口简单的通用工具（如 shell、SQL）；避免重叠的单一用途工具；留下守边界或测过有用的窄工具。
- 多 agent：说明什么时候值得分派；不强制分派；按每块需要的上下文分；不用固定角色（比如照着组织架构分）。
- 资源信号和持续性：让模型看到真实的时间和 token 上限；说清是快点收尾还是用满资源；模型停得太早时，写明哪类停顿不需要，但保留必需的批准；资源上限不要小到做不完，硬上限留作兜底。

## 审计命令

- Claude Code 的指令（CLAUDE.md、skill）：`claude update` 后在会话里跑 `/doctor prompt-audit`。
- 自建 harness 的提示、工具描述、skill：在 agent 的工作目录里跑 `/claude-api prompt-audit`。
- harness 代码：`/claude-api harness-audit`。无人值守的 harness 没有报告问题工具时会建议加上；项目里存了这些报告，就拿来当证据。
- 命令所在的 skill：https://github.com/anthropics/skills/tree/main/skills/claude-api
- 原文建议：改前改后跑评测，比分数和成本；指导之外的问题让 Claude 自己说。

## 原文链接到的相关资料

- https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- https://www.anthropic.com/engineering/harness-design-long-running-apps
- https://www.anthropic.com/research/building-effective-agents
- https://claude.dev/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models/
- https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/
- https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/
- https://code.claude.com/docs/en/goal
- https://platform.claude.com/docs/en/managed-agents/workflow-runs
- https://platform.claude.com/docs/en/build-with-claude/effort
- https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
- https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop

## 写 skill 的官方要求（2026-12-16 补）

- **Anthropic 官方 skill-creator**（anthropics/skills 里的 `skill-creator`，Apache-2.0），以下是转述：
  - “Writing Style”一节：讲清为什么，代替强压的 MUST；用心智理论，让 skill 通用，不要只针对几个例子。
  - “How to think about improvements”一节：
    - 从反馈里提炼一般规律，不加过拟合的小修补和压人的 MUST；
    - 保持精简，看运行过程；
    - 讲清为什么，全大写的 ALWAYS、NEVER 和特别死板的结构是黄旗；
    - 几次运行都写了同样的辅助脚本，就打包进 `scripts/`。
  - “Write the SKILL.md”和“Progressive Disclosure”两节：description 写得主动一点，因为模型容易少用 skill；正文尽量不超过 500 行，细节放进 references。
  - 测试和基准：对比有没有 skill 的结果，用真实的任务。
- **官方文档《Skill authoring best practices》**：https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
  - “Set appropriate degrees of freedom”一节，按任务的脆弱程度分三档：
    - 高：几种做法都行，看情况判断；
    - 中：有偏好的做法，允许变化；
    - 低：两边是悬崖的独木桥，比如必须按固定顺序跑的数据库迁移，要精确的步骤。
  - 建议在打算用的每个模型上都测一测。

## 相关的现成 skill（2026-12-14 查）

- 官方完整版：anthropics/skills 的 `claude-api` skill 里的 `shared/prompt-audit.md`、`shared/harness-audit.md`（Apache-2.0，2026-12-04 更新），在 Claude Code 里用 `/claude-api prompt-audit`、`/claude-api harness-audit` 调用。逐行出报告和 diff，只针对 Claude。
- 不限模型的改写版：github.com/DannyMac180/skills 的 `harness-audit`、`prompt-audit`（MIT，2026-12-09），README 说改编自这篇文章和官方 harness-audit。审 GPT、Gemini 等别家的 harness 时可以参考。
