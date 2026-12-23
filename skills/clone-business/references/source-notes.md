# 出处和取舍（2026-12-23）

做法来自 `../../distill-skill/SKILL.md`。除 `scripts/sweep.py`，都只借思路，没有搬原文。

| 来源 | 提交 | 许可证 | 学了什么 |
|---|---|---|---|
| Jakeschincariol/replica-skill | 77c9436 | MIT | 主干：从拆解到上线的分段、功能表、净室重写、读差评找机会、品牌清查。`sweep.py` 和它的测试直接收进来，许可证在 `scripts/sweep.LICENSE` |
| JCodesMore/ai-website-cloner-template | d0aa509 | MIT | 动效由滚动、点击、悬停还是时间触发；量真实数值 |
| Varalix-Digitech-Solutions/clone-team | 31e9862 | MIT | 看到的和推断的分开写；验收方不信开发者的汇报，一次找完全部问题；动效要真的操作 |
| Jane-xiaoer/claude-skill-web-clone | 0269e0e | MIT | 结论按证据分级 |
| Mahanaicoach/funnel-spy | ff2c37e | MIT | 从陌生人真正进来的地方走，不从首页导航走；付款页是最后一站 |
| emotixco/claude-skills-founder | 191d046 | MIT | 价格和融资都带链接和日期，"不知道"好过猜 |
| senlindesign/taste-skill | 6dce223 | 没写，只学思路 | 品味看取舍，尤其是故意不做的 |
| nbashaw/claude-cs | 28b4738 | MIT | 客服要能一处看到客人的全貌 |
| MarinJursic/production-readiness-checklist | 69cb8a6 | MIT | 上线检查要证据，不是打勾 |

## 官方文章怎么用的

- Anthropic《Effective harnesses for long-running agents》（2025-11）：复刻 claude.ai 的实验。先列 200 多条功能，全部标未通过，用 JSON，做的 agent 只能改通过状态；像真人一样用浏览器验；靠进度文件和 git 接续。总表和 `progress.md` 来自这里。
- 《Harness design for long-running application development》（2026-03）：做和评分开；到 Opus 4.6，冲刺拆分可以去掉，评的一方改成最后验一次。
- 《How the Claude Code team thinks about verification》（2026-11）：独立评分者最多让成功率高 10 个点，越难越明显；端到端测试最难糊弄；检查标准不能让被检查的改动碰到；三轮不过就找人。
- 《Rethinking Claude Code best practices》（2026-12）：先写验收标准再写代码，并且锁住；硬性要求用程序保证，不靠提示词。`freeze` 来自这里。
- Stripe 的上线清单和订阅通知文档、Creem 的代收方说明：收钱模块，2026-12-23 读。

## 弃掉的

- "一次只做一条功能"（2025-11 那篇）：补的是当时模型贪多做不完的短板，后来的文章已经放宽。改成"每条都真的能用"。
- 经理、前端、后端、测试一整队固定角色（clone-team）：官方 2026-10 的建议是默认一个主循环，只在上下文装不下或能并行时才分。
- 每个页面每轮全量回归：太贵，改成做完一批验一次。
- 逐像素对齐：我们合并多家，没有唯一的原站。
- 拆成 11 个独立 skill（replica-skill）：改成一个入口加模块，少占常驻的描述。
- 默认只做核心流程（replica-skill）：和用户"不许省"的要求相反，改成先列全，再由用户决定分批。
- "跳过"不计入得分、由做的人自己填完成（replica-skill 的 `parity.py`）：这是漏做的口子，所以重写成 `ledger.py`。
- 读对方打包后的代码、抓内部接口：法律风险大，合并多家也用不上。

## 自己加的

多家合并的规则、优势必须落到功能上、16 个业务块、锁定和改动留痕、运转模块的大部分、收钱按状态想、平台分账的提醒。

## 2026-12-24：参考太多，反而学不精

用户担心参考给多了，模型会随便做个网站交差。照着演了一遍：5 家站各标一句"看过"，只写一条"有一个首页"，其余 15 块写"暂时不需要"，规划和收工两道检查都通过。原来的脚本只管表里的事做没做，不管表薄不薄。

上游都没有解决：replica-skill 一次只学一个 App，还默认只做核心流程；ai-website-cloner-template 和 clone-team 是照一个站一比一还原，看得细，但不合并几家。学到的是它们共同的做法：一次对着一个原件，看完写成记录，建造时照记录做。

改了：一家学透、其余只看一点；检查拆解记录、入口数和证据是否真的存在；核心业务不许写"不需要"；第一次锁定要用户的原话；把表里薄的地方列给用户看。没有设"至少多少条"的硬指标：定了数，就会用凑数的条目来填。

## 没验证的

- 只测了两个脚本。还没用整套流程做过一门真实的生意。
- 16 个业务块是归纳出来的，遇到装不下的行业就在 `areas` 里加，并回来改默认清单。
- 脚本防漏做，防不住存心造假：手改两个 JSON 可以绕过。
