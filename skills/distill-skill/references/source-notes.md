# 出处和取舍（2026-12-23，当天第二版加了更新和自我改进）

都只借思路，没有搬原文。

| 来源 | 提交 | 许可证 | 学了什么 |
|---|---|---|---|
| Anthropic 官方 skill-creator | 随 Claude 分发 | Apache-2.0 | 说清为什么、从反馈提炼一般规律、保持精简、重复的活做成脚本 |
| coreyhaines31/makerskills 的 skillify | d1ca17e | MIT | 移植时分"留 / 改 / 加"，先查许可证，记提交号方便升级 |
| tripleyak/SkillForge | 4fc8bb4 | MIT | 同一个模型组成的评审团全票通过说明不了什么；能机械检查的交给程序 |
| obra/superpowers 的 writing-skills | 522986d | MIT | 规则的写法要对应失败的类型；漏掉必填项，用结构解决，不用叮嘱 |
| yaojingang/yao-meta-skill | 49ce5f2 | MIT | 一次性的任务不做成 skill |
| ruodou233/upgrade-audit | d764154 | MIT | 只报告不自动改；事实错比冗余先处理；删之前查实"没人用"；别把别人有意的改写当成漂移 |
| everyinfra/seo-skills 的自更新流程 | 8002f7e | Apache-2.0 | 变更先分成规则、事实、噪声再决定动不动；没读到不等于没变；事实集中在一张表 |
| rebelytics/one-skill-to-rule-them-all | b756325 | CC-BY-4.0 | 从真实工作的摩擦里改进；同一条规则第二次被违反，别再加字，改成程序拦 |
| skitse/bu-dai-biao 的 `evidence/rules-audit.md` | 本仓库子模块 | 自己的 | 本 skill 的主要经验来源，见下 |
| skitse/harness-unhobbling | 本仓库 | 自己的 | 逐条三问 |

## 自我改进的依据

2026-12-23 读。前三篇是论文，数字都来自它们自己的基准，不能直接套到这里。

- SkillOpt，<https://arxiv.org/html/2605.23904>：候选改动要在留出的题上严格更好才收，每步最多改 4 处并逐渐减到 2 处，拒掉的改动留着。对应"一次最多三处"、旧案例、"试过没收"。
- MetaSkill-Evolve，<https://arxiv.org/html/2607.05297>：连改进方法一起改，比只改 skill 分数高；每 2 轮改一次方法好于每 8 轮；只试过一层递归，更深没有数据。对应"每两三个 skill 看一遍"和只递归一层。
- RSEA，<https://arxiv.org/html/2606.28374>：没有关口时，练习题满分，新题只有 66.7。对应"没有关口只会骗自己"。它有关口的版本也只高到 67.3，所以别指望关口本身带来进步。
- Warp 的做法，<https://claude.com/resources/articles/how-warp-builds-self-improving-agents-on-claude>：人的反馈进来，改进 skill 提出小改动，人来合并；少量详细反馈胜过大量点赞。没有给数字。最接近一个人用的情形。
- OpenAI《Rethinking skills and prompts for GPT-6 Astra》，<https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra>：根文件只做路由，删掉过细的步骤和给旧模型的强硬措辞。

"一次三处""第二次再改"是照这些折算的，没有单独测过。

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

四类取舍和判断新旧的经验、从要办成的事画结构、判断该改哪一层、关口只能由用户改、`upstream.py`、用真实取舍做的旧案例。

## 没验证的

没有做过有无本 skill 的对比，也没有证据说自我改进的循环真的会让它变好，目前只转了一圈。用它做出来的有 clone-business、lab-playbook、seo-geo，更新过 bu-dai-biao。
