# 出处和取舍（2026-12-23）

做法来自 `../../distill-skill/SKILL.md`。都只借思路，没有搬原文和代码，两个脚本是自己写的。

| 来源 | 提交 | 许可证 | 学了什么 |
|---|---|---|---|
| everyinfra/seo-skills | 8002f7e | Apache-2.0 | 证据分级、哪些信号已停用、中文平台数据的口径、事实集中一处。最全的一家 |
| coreyhaines31/marketingskills | 52e78c7 | MIT | 引用和推荐分开、第 8 到 20 位先改、AI 说错时追源头、对照题、因果的三种说法 |
| AgriciDaniel/claude-seo | f599db7 | MIT | 每个说法只能用对应的那个爬虫来证明 |
| zubair-trabzada/geo-seo-claude | 989cae0 | MIT | 主要学它的问题清单：把服务器渲染的站误报成 JS 站、缺的分数靠估、"提高 10 分引用多 15–25%"被人追问出处 |
| Auriti-Labs/geo-optimizer-skill | a7db2bc | MIT | 问题清单：把样式表当正文、中文按空格数词。作者自己说，准备度分数和真实引用是两回事 |
| deepakness/google-ai-search-optimization | 25218b4 | 没写，只看了 README | 只跟官方指南走 |

另外只看了目录、没细读：mykpono/ultimate-seo-geo、umutxyp/Seo-Promt-Master、onvoyage-ai/gtm-engineer-skills、liangdabiao/GEO-Content-Optimizer-Skill、cxcscmu/AutoGEO、UnderleveledBuilder/awesome-seo-geo-skills。

官方文档、论文、监管文件的出处都在 `facts.md`。

## 为什么合成一个

Google 写明 GEO 仍然是 SEO；真实引用的研究也指向对题和排得靠前。拆成两个，会出现两份互相打架的内容建议。

## 2026-12-24 第二版：不只是网站

用户会用在自己的网页产品、网站和科研软件上。第一版照着现成的 SEO skill 写，默认是已经有流量的商业网站。往上抽成"每样东西有自己的货架"，加了 `shelves.md`、`research.md`、`ghfind.py`。读过的 SEO skill 里没有一家管这块，规则都来自各平台自己的文档，见 `facts.md`。写过一节怎么推广 agent skill，用户的 skill 是自用的，用不上，删了。

`content.md` 里"新产品从零起步"是拿一个还没上线的在线工具走查时发现缺的。那一节是判断，没有单独的出处，也没有验证过。

## 弃掉的

- 总分和加权打分（几乎每家都有）：没有一家验证过分数和被引用的关系。
- "134 到 167 字的答案块""每 100 字一个数据"之类的配额：没有出处，或者来自一次观察。
- llms.txt、FAQ schema 当作提高引用的办法：官方否定，或对照实验没测出作用。
- 论文里的"+41%"当成可期待的收益：后来的研究不支持推广。
- 几十个子 skill、上百个脚本、一批审计子 agent：最全的那家参考文件有 300 万字节。这里留判断和两样模型自己容易做错的检查，其余用成熟工具。
- 平台引用偏好的精细百分比：半年就变。留方向，要求自己测。
- 18 个国家的市场页：先只写了大陆。韩国、日本、俄罗斯等用本地引擎的市场，做的时候要另查。

## 自己加的

拿得到、对得上、信得过、量得出的顺序；抽样按题算误差，加对照题；国内 2026 年的处罚和监管；Bytespider 的官方文档（上面最全的那家写的是没有）。

## 没验证的

- 没有拿真实站点从头做到看见效果，也没有和不用 skill 对比过。
- `sitecheck.py` 在几个公开站上跑过，防火墙按 IP 拦爬虫的情况它查不到。
- `visibility.py` 用"题数"当样本量，偏保守，小变化会报"看不出"。
- 国内处罚读的是媒体报道，不是处罚书。
