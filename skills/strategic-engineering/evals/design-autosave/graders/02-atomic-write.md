---
type: llm
focus: trace
weight: 1
---

design.md 写盘是原子的：先写临时文件，刷盘（fsync 或等效），再改名替换
