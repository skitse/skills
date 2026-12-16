# 出处笔记

以下内容都是转述，原文以出处为准。

## 概念

- **战略式编程和战术式编程**：John Ousterhout，《A Philosophy of Software Design》第 3 章“Working Code Isn't Enough”。
- **概念完整性**：Fred Brooks，《人月神话》第 4 章，书中称它是系统设计里最重要的考量。
- **按十倍增长设计、一百倍之前准备重写**：Jeff Dean，《Designs, Lessons and Advice from Building Large Distributed Systems》，LADIS 2009。
- **红旗和原则**（`red-flags.md`）：Ousterhout 的书。整理时参考了 markduan/a-philosophy-of-software-design-skills（MIT，https://github.com/markduan/a-philosophy-of-software-design-skills）的速查卡，用中文重新写过。

## 分层里引用的专业做法（`architecture.md`）

- **Blender**（GPL，只读、只引用），源码路径相对 `source/blender/`：
  - 雕刻分块：`blenkernel/intern/pbvh.cc`
  - 显示局部上传：`draw/intern/draw_pbvh.cc`
  - 图片局部更新：`imbuf/intern/util_gpu.cc`
  - 图片撤消按 64 块：`editors/space_image/image_undo.cc`
  - 隐式共享：`blenlib/BLI_implicit_sharing.hh`
  - 自动保存和写盘：`windowmanager/intern/wm_files.cc`、`blenloader/intern/writefile.cc`
  - 后台任务：`WM_jobs`
  - 依赖图：depsgraph
  - 操作符：wmOperatorType
- **chili3d**（AGPL，只读）：命令装饰器 `packages/core/src/command/decorator.ts`；事务 `packages/core/src/foundation/transaction.ts`；撤消 `packages/core/src/foundation/history.ts`。
- **Seamly2D**（GPL，只读）：带版本的格式描述 `src/libs/ifc/schema/pattern/`（几十个版本）；转换器 `src/libs/ifc/xml/abstract_converter`；每个操作一条撤消命令 `src/libs/vtools/undocommands/`。
- **Manifold**（Apache-2.0）：布尔运算引擎，Blender 4.5 起用它做布尔运算；输出记着每个三角形来自原来哪个面（`include/manifold/mesh.h` 的 `runOriginalID`、`faceID`）。
- **SculptGL**（MIT）：跟手的雕刻在主线程上，只算笔刷碰到的点。
- **CLO**：缝合线定在纸样的边和边之间，三维里只是大致摆放（官方帮助“Segment Sewing”“M:N Segment Sewing”）。

## 来源

这份技能的做法，来自 2026-12 一个 3D 打版软件项目里的一次全面整改：
- 先查出几十项“能跑但不能生产”的问题；
- 再从问题归纳出缺失的机制，按层重做；
- 用户提出的要求：一次想全不返工、用最好的引擎、不过度测试、照实汇报。
