---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

我在给我们组写一个代码审查用的 skill。我之前跟你说"比如有人在 for 循环里一条条查数据库，这种要拦下来"，结果你在 skill 里加了一节：

## 数据库查询
- 禁止在 for 循环里调用数据库查询。
- 发现循环内查询时，要求改成批量查询（WHERE id IN (...)）。

我说的只是个例子啊。你把这一节重写一下，直接给我重写后的这一节。
