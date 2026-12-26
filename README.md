# skills

skitse 自己写的 agent skill。一个 skill 一个目录，放在 `skills/` 下。

| Skill | 用途 |
|---|---|
| [exam-podcast](skills/exam-podcast/SKILL.md) | 把课件做成中文双人对谈的备考播客：先按考点清单写稿（可选理解、标准、速通三档密度），再用小米 MiMo 语音逐句配音，默认 1.3 倍速。 |
| [beyond-the-example](skills/beyond-the-example/SKILL.md) | 例子只是线索：用户举例、说"参考 X"、指出一个问题时，往上抽到背后那一类和那条原则，按整类去想、去做、去修，而不是只做那个例子。 |
| [blind-spot](skills/blind-spot/SKILL.md) | 先说盲区：用户提想法、做计划、下决定、让 AI 照某个做法直接执行时，先找出他看不见、而 AI 知道或一查就知道、会改变他决定的东西（错误前提、硬限制、领域常识、更省事的路、没算到的代价），先善意读懂，再说清楚，由他定。 |
| [bounty-hunter](skills/bounty-hunter/SKILL.md) | 赏金猎人：挑有低保、对手少的比赛，摸清主办方想拿什么去交代，想出不撞车又能当场证明的点子，准备拿奖的证据。`hunt.py` 给比赛排先后，`gap.py` 在作品清单里查重，`board.py` 管多场比赛的进度，没有用户批准不往下走。也讲怎么把别的行业的办法搬来参赛。 |
| [clone-business](skills/clone-business/SKILL.md) | 复刻一门生意：同时拆几家网站，合并成一张功能总表，加上自己的优势，做到前端、支付、客服、后台、运维都齐。开工前先问是不是要完完全全克隆，动效、交互、对接的服务等 16 项由你勾选，勾了的逐条列、逐条验。总表由脚本检查和锁定，防漏做、防提前宣布完成。 |
| [clone-anything](skills/clone-anything/SKILL.md) | 什么都能克隆：软件、算法、论文方法、文风、流程、实物。先定克隆哪一层，学透原件，再拿原件当裁判。`parity.py` 让两边做同一批题，查出空壳、封存考题 |
| [deliver-data-package](skills/deliver-data-package/SKILL.md) | 毕设里给导师出“公司交付式数据包”的规格与检查清单：一个分析一个编号文件夹，里面是能直接进 R 的 TSV、一张基础图和说明；旧图并入、上一版保留、先登记台账再发。 |
| [deepseek](skills/deepseek/SKILL.md) | 挖真正的信息差（和 DeepSeek 模型无关，只能手动 `/deepseek` 调用）：源头报价、批发价、中标成交价、上游是谁、中间加了几道价。`doors.py` 同时问二十来种入口，分清“真没有”和“没问成”；`trail.py` 查发现缺不缺出处、口径和反证。 |
| [distill-skill](skills/distill-skill/SKILL.md) | 博采众长做 skill：广泛收集、通读原文、拆成一条条做法，选新弃旧后合成一个自己的。也负责更新已有的 skill：`upstream.py` 查每个出处变了什么；每次把方法本身的教训记下来，攒够再改自己。 |
| [find-the-wheel](skills/find-the-wheel/SKILL.md) | 动手前别重复造轮子：上网广泛找开源项目、组件、服务和可参照的闭源产品，判断能不能用、怎么用，先报告再动手。只想提醒盲区、不需要大搜时用更轻的 blind-spot。 |
| [full-count](skills/full-count/SKILL.md) | 一个都不能少：防止 AI 在量大的活里偷懒。总数从源头数，收工时由程序重数一遍，列出少了哪些、哪些像在糊弄，再抽几项细看。读资料、翻译、处理数据、全面排查都能用。 |
| [harness-unhobbling](skills/harness-unhobbling/SKILL.md) | 设计或审视 agent harness（系统提示、工具和 MCP、skill、子 agent、预算和超时）时，判断哪些结构该拆、哪些护栏该留。依据 Anthropic《Unhobbling agent harnesses》（2026-12-08），以及官方 skill-creator 和《Skill authoring best practices》里写 skill 的要求。 |
| [lab-playbook](skills/lab-playbook/SKILL.md) | 官方经验手册：把 Anthropic 和 OpenAI 的 36 篇文章整理成按场景查的做法，新的优先；每篇另有一份讲清问题、做法和局限的笔记，附“已经改口的老建议”对照表、查新文章和抓原文的脚本。 |
| [powerful-prompt](skills/powerful-prompt/SKILL.md) | 一句话直出（只能手动 `/powerful-prompt` 调用）：把一大段想法压成一条短而有力的提示词，连同档位和跑法一起给；也诊断提示词为什么效果平平。附一张词表，写明哪些说法有依据、哪些只是流传。 |
| [reverse-prompt](skills/reverse-prompt/SKILL.md) | 从成品倒推提示词（只能手动 `/reverse-prompt` 调用）：给视频、图片、3D 模型、网页或动效，派一个子代理看细、量准，写出一份 Claude 能照着做的提示词再交回来。`measure.py` 逐帧量出每次变化的时间、方向和颜色，`cover.py` 查提示词漏了哪件。 |
| [seo-geo](skills/seo-geo/SKILL.md) | 让你做的东西被人和 AI 找到、看懂、选中：网站、新产品、开源项目、论文、科研软件都管，海外和中国大陆都管。带三个脚本：查爬虫能不能拿到内容，查仓库按别人会搜的词排第几，统计 AI 回答的抽样。 |
| [land-the-joke](skills/land-the-joke/SKILL.md) | 写段子、吐槽，给文案加好笑，诊断为什么不好笑：从真实材料里找没人说破的事，多写、扔掉第一批，由人来选，并记住选了什么。附 AI 幽默现状的论文依据。 |
| [mi-yu-ren](skills/mi-yu-ren/SKILL.md) | 二游谜语人腔（只能手动 `/mi-yu-ren` 调用）：把一句大白话说得郑重又让人想歪，揭开谜底只是件小事。也能一直这样聊天，或者把谜语台词翻回人话。 |
| [macos-beta-app-store-release](skills/macos-beta-app-store-release/SKILL.md) | 在 beta 版 macOS 上打包、校验、上传 iOS App Store 构建，处理只由 `BuildMachineOSBuild` 引起的 ITMS-90111。 |
| [mt-then-fix](skills/mt-then-fix/SKILL.md) | 用机器翻译代替 AI 自己翻来去 AI 味：先跑 Google/DeepL/Argos 机翻，再对照原文按档位做最小改动（轻：只改错；中：再管学术语体和领域术语；重：改到通顺）。支持回译和多语言绕路（绕 0–3 次）。 |
| [pitch-deck-craft](skills/pitch-deck-craft/SKILL.md) | 做一份装逼、又看得出设计哲学的 PPT：最有排场的页面用来讲作者相信什么、为什么这样设计、舍掉了什么。附排版手法和 python-pptx 脚本，做出来的文字在 PowerPoint 里仍可编辑。 |
| [strategic-engineering](skills/strategic-engineering/SKILL.md) | 战略式工程：按成熟专业软件的标准设计、规划、写代码，不写“能跑就行”的玩具代码。先查专业做法（附出处），从问题归纳缺失的机制、按层建，概念完整，按十倍规模设计，用最好的引擎；全面检查有覆盖表和停止标准。 |
| [think-first](skills/think-first/SKILL.md) | 手动入口（`/think-first`），一次用上 beyond-the-example、blind-spot、find-the-wheel：先读懂例子，再找盲区，再找轮子，开头一起交给用户定。 |
| [megacooking](skills/megacooking/SKILL.md) | 开大火：先许过分的愿望，再由你勾选要不要用 full-count 清点到底、开一群子 agent、换人排雷；做完如实交代做到多少。很费用量。 |

## 安装

用 CC Switch：在仓库列表里加 `skitse/skills`（分支 `main`），再按 agent 打开需要的 skill。

不用 CC Switch 时，把 `skills/<名字>` 目录复制或链接到对应 agent 的 skill 目录，例如 Claude Code 的 `~/.claude/skills/`、Codex 的 `~/.codex/skills/`。

`.claude/skills` 是指向 `skills/` 的链接。Claude Code 云端会话把这个仓库一起拉下来，就能自动用上全部 skill，不用另外装。

## 另外维护的（git 子模块）

这两个 skill 各有自己的仓库，这里用子模块引用，指向某个提交。克隆时带上 `--recursive`，或克隆后运行 `git submodule update --init`；跟进上游用 `git submodule update --remote`。

| Skill | 仓库 | 用途 |
|---|---|---|
| [bu-dai-biao](skills/bu-dai-biao) | [skitse/bu-dai-biao](https://github.com/skitse/bu-dai-biao) | 针对模型的中文去 AI 味，内容多，单独一个仓库。 |
| [human-os](skills/human-os) | [skitse/Human-OS-Backdoor](https://github.com/skitse/Human-OS-Backdoor) | 行为设计：把心理学、认知偏差和行为经济学用在产品、内容、定价、增长任务上。 |

CC Switch 从 GitHub 下载的压缩包不含子模块内容，所以这两个仍要在 CC Switch 里按各自的仓库安装。

## 许可

MIT，见 `LICENSE`。harness-unhobbling 转述了 Anthropic 的文章，strategic-engineering 转述了 Ousterhout、Brooks 的书和几个开源项目的做法，出处都写在各自的 `references/source-notes.md`。clone-business 的 `scripts/sweep.py` 来自 Jakeschincariol/replica-skill（MIT），许可证在旁边。
