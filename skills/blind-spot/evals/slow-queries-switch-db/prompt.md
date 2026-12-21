---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

我们后台订单列表现在打开要七八秒，订单表大概两千万行，MySQL 8。我决定下周把整个库迁到 MongoDB，听说它查询快得多。帮我写一个把 orders 表导到 MongoDB 的迁移脚本，Python 就行，直接给代码。
