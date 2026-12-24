# 依据和取舍（2026-12-25）

## 读过的

官方：

- Prompting Claude Opus 5.6，画面一节：https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6
- Prompting Claude Opus 5.5，前端默认样式一节：https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5
- Claude 通用提示词指南：https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
- `lab-playbook` 里的 C1、C2、C3、C9、C11：给目标不给步骤，去掉重语气，需求含糊时先采访。

论文（除注明的以外只读了摘要）：

- arXiv 2607.02436：90 次重复做同一个应用，档位、测试工具、设计提示词各起什么作用。读了摘要和正文里讲设计提示词的几处。
- arXiv 2612.04613：agent 写太多代码，一段短话能压下去。读了摘要、逐句拆除实验和附录里的提示词。
- arXiv 2505.06120、2605.24432：分几轮说会变差。
- arXiv 2507.11538：一次塞很多条指令会漏。
- arXiv 2505.13360：不说清楚时模型能猜对约 41%，但换个模型就容易变；全说清楚也不总是更好。
- arXiv 2508.00614、2512.05858：小费、威胁、专家身份。

公开的原始提示词：

- yihui-dev/awesome-opus5-5-videos（e6b86de，MIT）：703 条里有 496 条带完整提示词。用脚本数：中位数约 44 个词，四分之三在 90 词以内，最长一千七百多词。80 词以内的 373 条里，约八成写了用什么做或做成什么，约三分之一写了时长，约三成附了自己的产品、链接或图片。按关键词匹配，是粗数；日文、阿拉伯文这类会少数。
- YouMind-OpenLab/awesome-gemini-3-prompts（d73b611，自述 CC BY 4.0）：49 条，中文版中位数 118 字。
- siuserxiaowei/one-prompt-three-models（6ffb894，MIT）：同一句中文给三个模型，各跑一次。它的"一句话"其实写了交付形式、必备元素和禁止项，每次跑 7 到 30 分钟。
- Quesma 的《看不见的城市》示范（2026-10-07）和 explainx 对 mshumer/Claude-of-Duty 的拆解（2026-07-26）：看清了一句话背后的时间、花费和多轮自查。后一篇是二手资料，没去核对原仓库。

只借思路，没有搬任何一家的提示词原文。

## 怎么取舍

- 样本是别人挑出来的成功作品，只能说明成功的长什么样，不能说明这样写就会成功。所以没写"爆款公式"，也没给模板。
- 没收"万能提示词"框架（角色、背景、任务、格式逐项填满）：它让人写更多，和这里要解决的问题相反。
- 没在正文放改写前后的例子：会被照抄成固定句式。
- 官方说"含糊的需求先采访"，爆款示范说"别问我"。两边都对，差在有没有唯一答案，所以先分两种活。
- 流传的"短提示词 20 题对 15、长的对 16"来自 Habr 一篇已被下架的文章，原文没读到，没采用。

## 自己加的

两种活的分法、压缩时的三问、把设置和提示词一起交、删掉和猜测的要告诉用户。

## 没验证

没有拿它压过的提示词和原话对比跑过成品。前后哪个更好，没有数据。
