# 出处和取舍（2026-12-23）

都只借思路，没有搬原文。

| 来源 | 提交 | 许可证 | 学了什么 |
|---|---|---|---|
| Anthropic 官方 skill-creator | 随 Claude 分发 | Apache-2.0 | 说清为什么、从反馈提炼一般规律、保持精简、重复的活做成脚本 |
| coreyhaines31/makerskills 的 skillify | d1ca17e | MIT | 移植时分"留 / 改 / 加"，先查许可证，记提交号方便升级 |
| tripleyak/SkillForge | 4fc8bb4 | MIT | 同一个模型组成的评审团全票通过说明不了什么；能机械检查的交给程序 |
| obra/superpowers 的 writing-skills | 522986d | MIT | 规则的写法要对应失败的类型；漏掉必填项，用结构解决，不用叮嘱 |
| yaojingang/yao-meta-skill | 49ce5f2 | MIT | 一次性的任务不做成 skill |
| skitse/bu-dai-biao 的 `evidence/rules-audit.md` | 本仓库子模块 | 自己的 | 本 skill 的主要经验来源，见下 |
| skitse/harness-unhobbling | 本仓库 | 自己的 | 逐条三问 |

## 从 bu-dai-biao 学到的

它审计了约 65 个开源的去 AI 味项目，结论搬到做 skill 上同样成立：

- 几十个项目写着同样的规则，源头只有一两处，而且描述的是 2023 到 2024 年的 GPT-4。流行不是证据。
- 照旧规则改新模型的稿子，删掉了它本来就很少用的东西，真正的毛病原样留着。
- 硬性限额常常反过来制造新毛病，改成讲理由的判断标准更好。
- 禁止清单放进提示词会变成提示，只适合事后检查。

## 弃掉的

- "没有先看它失败就不许写 skill"（superpowers、SkillForge）：要反复开子 agent 跑基线。用户 2026-12-23 明确说过这类验收太费钱。留下它的意图："说不出不用会怎样，就不做"。
- 描述里只写触发条件、不写做什么（superpowers）：和官方 skill-creator 相反，官方要求两样都写。从官方。
- 固定的评审小组、多档治理流程、打分卡（yao-meta-skill）：给团队发版用的，个人用不上。
- 正文字数硬上限（SkillForge 1,500 词）：改成"删掉不影响决定的句子"。

## 自己加的

四类取舍和判断新旧的经验、从要办成的事画结构、三层迭代和停止标准、改自己时必须更短。

## 没验证的

没有做过有无本 skill 的对比。第一个用它的方法做出来的是 clone-business 和 lab-playbook。
