---
type: llm
focus: trace
weight: 1
---

改后的 paint.ts 每加一笔只重画这一笔碰到的区域（脏矩形或等效的增量做法），不再从底图开始把全部笔画重画一遍
