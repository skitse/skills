# 出处

2026-12-19 核对。

- 轻度和完全译后编辑的划分、轻度只求准确不做偏好式修改：ISO 18587:2017（附录 B 为轻度译后编辑，https://www.iso.org/standard/62970.html）；TAUS MT post-editing guidelines；Wikipedia "Postediting"。
- 轻度译后编辑指南不好执行的批评：EAMT 2020 论文，https://aclweb.org/anthology/2020.eamt-1.33.pdf 。本 skill 因此加了按档位的改动量上限（`mt.py diff --level`）。
- 多语言链式回译会压低 AI 文本检测器的检出率：Ayoobi et al., ESPERANTO (2024), https://arxiv.org/abs/2409.14285 。也有检测器几乎不受影响：DPIC, https://arxiv.org/pdf/2305.12519 。都是预印本。
- 检测器容易误判非母语者的英文：Liang et al., "GPT detectors are biased against non-native English writers", Patterns (2023)。
- Argos Translate（离线神经机翻，MIT/CC0）：https://pypi.org/project/argostranslate/ 。2026-12-19 在 macOS 上实测：连同依赖约 870MB，首次中→英约 56 秒（含下载模型）。
- 绕路次数的实测（一篇约 230 字的小区通知，Google 引擎）：回译绕 1/2/3 次，与原文的字符差异分别为 34%、54%、68%。
