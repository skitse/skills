# 会变的事实

除另外注明，都在 2026-12-23 查过一手页面。到了复查日期，或要靠它做大决定时，重新打开来源；改了就直接换掉原句。`../../distill-skill/scripts/upstream.py` 会列出到期的行。

## Google

- 出现在 AI Overviews 和 AI Mode，不需要特殊文件、特殊标记、切块或专门改写；页面要能被收录、能显示摘要。llms.txt 对 Google 搜索没有作用，也没有坏处。复查：2027-02-20 <https://developers.google.com/search/docs/fundamentals/ai-optimization-guide>
- Search Console 的"Search generative AI"开关：默认纳入，2026-08-31 起全球可用。排除后不出现在 AI 功能里，不影响普通排名，也不管训练。复查：2027-02-20 <https://support.google.com/webmasters/answer/16908024>
- 生成式 AI 报告：有点击、展示、点击率，按页面、国家、设备、日期看；没有具体查询和排名。接口里用 `scope: "generativeAi"`，数据从 2026-05-18 起。复查：2027-02-20 <https://developers.google.com/search/blog/2026/12/search-console-api-ai-platforms>
- 垃圾内容政策包括"试图操纵生成式 AI 回答"，以及批量内容、站点声誉滥用、隐藏文字、劫持返回键。复查：2027-02-20 <https://developers.google.com/search/docs/essentials/spam-policies>
- AI 写的内容可以，批量又没有新增价值的不行；发布前要核对事实。复查：2027-03-20 <https://developers.google.com/search/docs/fundamentals/using-gen-ai-content>
- 已停用的展示样式：FAQ（2026-05-07）、HowTo（2023-09）、练习题（2026-01）。现在支持的看官方列表。复查：2027-02-20 <https://developers.google.com/search/docs/appearance/structured-data/search-gallery>
- Search Console 从 2025-05-13 到 2026-04-27 的展示、点击率、平均排名有记录错误，点击不受影响。跨这段时间只比点击。这条转自 everyinfra/seo-skills 的核对，没有自己重开。<https://support.google.com/webmasters/answer/6211453>
- 所有改动的时间表：<https://developers.google.com/search/updates>

核心网页指标，看 75 分位：LCP 不超过 2.5 秒，INP 不超过 200 毫秒，CLS 不超过 0.1。FID 已在 2024 年被 INP 取代。复查：2027-06-20 <https://web.dev/articles/vitals>（同样转自上面那家的核对）

## 爬虫

复查：2027-02-20

| 名字 | 用途 | 挡了会怎样 | 看不看 robots.txt |
|---|---|---|---|
| Googlebot | Google 搜索和它的 AI 功能 | 从 Google 消失 | 看 |
| Google-Extended | 只是一个开关：Gemini 训练和部分产品的取材 | 不影响搜索收录和排名 | 看 |
| Bingbot | Bing、Copilot | 两边都没有 | 看 |
| OAI-SearchBot | ChatGPT 搜索 | 不出现在搜索回答里，可能还有导航链接 | 看，约 24 小时生效 |
| GPTBot | OpenAI 训练 | 不影响 ChatGPT 搜索 | 看 |
| ChatGPT-User | 用户让它打开某页 | 不决定搜索收录 | 不一定 |
| Claude-SearchBot | Claude 搜索 | 可能降低出现机会 | 看 |
| ClaudeBot | Anthropic 训练 | 不影响搜索 | 看 |
| Claude-User | 用户让它打开某页 | 用户指定时也打不开 | 看 |
| PerplexityBot | Perplexity 搜索，不用于训练 | 不出现在它的结果里 | 看 |
| Perplexity-User | 用户让它打开某页 | | 一般不看 |
| Baiduspider | 百度 | 从百度消失 | 看；广告类的变体不看 |
| Bytespider | 头条搜索；文档没提豆包和训练 | 头条搜索收不到 | 按名字写规则 |

来源：[OpenAI](https://developers.openai.com/api/docs/bots)、[Anthropic](https://support.claude.com/en/articles/8896518)、[Perplexity](https://docs.perplexity.ai/guides/bots)、[Google](https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers)、[百度](https://ziyuan.baidu.com/college/articleinfo?id=1192)、[头条](https://zhanzhang.toutiao.com/docs/intro/26899)（要用浏览器打开）。

Bing 的 AI Performance 报告给出引用次数、被引页面和一部分取材查询。复查：2027-02-20 <https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/>

## 研究说了什么

| 结论 | 怎么来的 | 局限 |
|---|---|---|
| 加引语、统计、出处，回答里的可见度最多升约 40% | [GEO 论文](https://arxiv.org/abs/2311.09735)，GPT-3.5 模拟，KDD 2024 | 来源已经放进候选里；不涉及能不能被搜到 |
| 多数改写方法基本无效，常常伤排名；让来源排得靠前更有用；用的人越多收益越小 | [C-SEO Bench](https://arxiv.org/abs/2506.11097)，NeurIPS 2025 | 模拟环境 |
| 最稳的是内容对题和位置；没有一种技术显示稳定、跨平台的因果效果 | [45 篇研究的综述](https://arxiv.org/abs/2607.14035)，2026-07 | 单作者预印本 |
| 页面和问题对题最能预测被引用；结构化数据和 FAQ 的作用，在同一个域名内比较就消失 | [约 200 万条真实引用](https://arxiv.org/abs/2609.35077)，2026-09 | B2B 软件，观察性 |
| 新加结构化数据，AI 引用没有明显提升 | [Ahrefs，1,885 页对照](https://ahrefs.com/blog/schema-ai-citations/)，2026-05 | 都是本来就常被引用的页 |
| 价格写明、日期新、对题，更容易被先引用；含糊的说法吃亏；排版没有作用 | [两两对照实验](https://arxiv.org/html/2605.25517)，SIGIR 2026 | 模拟，只有两个候选 |
| 第二天引用就换掉 50%（AI Overviews）到 80%（Gemini、Copilot），多数会在 20 天内回来 | [Ahrefs，3.75 万条引用](https://ahrefs.com/blog/how-stable-are-ai-citations/)，2026-10 | 一个月的数据 |
| 外部提及和 AI 可见度相关系数 0.6 到 0.75 | [Ahrefs，1 万个品牌](https://ahrefs.com/blog/mention-types-ai-visibility/)，2026-11 | 相关，作者自己说不能当因果 |

Ahrefs 卖 SEO 工具，它的数据当厂商研究看。`reputation.md` 里"69%"那条是 Lily Ray 的统计，转自 coreyhaines31/marketingskills，没有打开原文。

复查：2027-06-20

## GitHub

- GitHub 仓库搜索默认看仓库名、简介、标签；2026-12-24 拿几个仓库试，简介里没有的词就搜不到。标签最多 20 个，小写字母、数字、连字符。复查：2027-06-20 <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics>

## 科研

- Snakemake 工作流目录：自动搜 GitHub 收录。README 要有 snakemake 和 workflow 两个词，要有 `workflow/Snakefile`；想标"标准用法"，还要 `config/README.md` 和根目录的 `.snakemake-workflow-catalog.yml`。发过版本的仓库，它只抓最新的**非预发布**版。复查：2027-06-20 <https://github.com/snakemake/snakemake-workflow-catalog>
- bio.tools 的指南写明：多工具工作流去 WorkflowHub，不收在那里。复查：2027-06-20 <https://biotools.readthedocs.io/en/latest/curators_guide.html>
- WorkflowHub：可从 GitHub 导入，会读 `CITATION.cff`，要先加入或新建团队（官网拒绝抓取，来自搜索摘要，做之前自己打开看）。<https://about.workflowhub.eu/docs/registering_workflows/registering-a-workflow/>
- Google Scholar 收论文、预印本、学位论文、技术报告；没提软件。复查：2027-06-20 <https://scholar.google.com/intl/en/scholar/inclusion.html>
- Zenodo：`.zenodo.json` 和 `CITATION.cff` 都在时只读前者。复查：2027-06-20 <https://help.zenodo.org/docs/vcs/describe-software/>
- JOSS：投稿前至少六个月公开历史，要有研究使用的证据，用了 AI 要声明。复查：2027-06-20 <https://joss.readthedocs.io/en/latest/submitting.html>
- 大模型给参考文献时偏向高被引论文（GPT-4o，1 万篇论文）：<https://arxiv.org/abs/2504.02767>（只读了摘要）。没找到专门测"AI 推荐哪个科研软件"的研究。

## 中国大陆

- 百度普通收录：接口推送、sitemap、手动提交。<https://ziyuan.baidu.com/college/articleinfo?id=3329> 会执行 JavaScript 的说法来自 2017 年。<https://ziyuan.baidu.com/wiki/990>
- 百度没备案的站，sitemap 每天只能提交 1 个文件（2021 年公告，转自 everyinfra/seo-skills）。<https://ziyuan.baidu.com/college/articleinfo?id=3019>
- 百度 AI 流量分析：2026-09-15 公告，分阶段开放，只算传统搜索里的 AI 回答。复查：2027-02-20 <https://ziyuan.baidu.com/college/articleinfo?id=3519>
- DeepSeek：2026-10-17 更新说明，用自己的搜索引擎，过滤 GEO 操纵。复查：2027-02-20 <https://api-docs.deepseek.com/zh-cn/updates>
- 引用来源：复旦的预印本（2026-10，数据是 3 月的）测得，文心最常引用百家号（20.0%），豆包是头条（13.6%），千问是百度（10.1%），DeepSeek 最高的一家只有 3.1%。<https://arxiv.org/html/2610.11932> 另一份 614 个问题的研究方向相近，豆包 App 引用抖音更多；作者来自做 GEO 数据的公司。<https://arxiv.org/abs/2607.15771> 复查：2027-03-20
- 网信办专项行动，2026-04-30。<https://www.cac.gov.cn/2026-04/30/c_1779289298718765.htm>
- 315 晚会，2026-03-15。<https://tv.cctv.com/2026/03/15/VIDEmX0VdYf9DeKI87GYEfqF260315.shtml>
- 杭州西湖，2026-11-12，罚 100 万元，涉及 170 多万篇（媒体报道，没读到处罚书原文）。<https://china.caixin.com/2026-12-20/102517343.html> 深圳、广州、北京的几例在 5 万到 12 万。<https://www.thepaper.cn/newsDetail_forward_34633777> 复查：2027-02-20
- AI 生成内容标识办法，2025-09-01 起施行，第十条管发布的人。<https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm>
- 没找到：元宝、Kimi、千问、豆包、DeepSeek 的官方爬虫文档；百度怎么挑 AI 引用来源；专门针对 GEO 的市场监管规章。没找到不等于没有。
