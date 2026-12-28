# 演练场 01 · 软件/工具研发与存量重构闭环（10 分钟跟跑）

> **模拟场景**：接手一个已经写了一半的工时统计小工具，原始需求模糊且代码里已有历史创可贴补丁；旧测试全绿但真实口径错漏百出。

## 快速体验步骤（直接复制以下 Prompt）

1. **存量只读摸底 + 对齐定界（`/gw-align`）**：
   > 用 `/gw-align` 先只读查看 `examples/01-tool-project/` 里的 `BRIEF_RAW.md`、`src/tracker.py` 和 `tests/test_tracker.py`，找出需求盲区、现有代码的真实缺陷和必须保留的既有行为，用大白话复述并写入 `.groundwork/state.md`，确认前不要改代码。
2. **定位根因并做减法重构（`/gw-untangle`）**：
   > 用 `/gw-untangle` 追查重复任务 ID 静默覆盖和小数工时浮点误差的首个错误决策，给出不打创可贴的最小充分重构方案与回归测试。
3. **独立只读验收（`/gw-verify` L2）**：
   > 用 `/gw-verify` 委派只读子智能体 `gw-verifier` 运行 `python3 verify_case.py` 和 `python3 -m unittest discover -s tests`，按三态表输出实物证据。
4. **沉淀项目规范（`/gw-distill`）**：
   > `/gw-distill` 把刚才总结出的工时口径和校验命令沉淀到项目 `.agents/skills/`。

## 裸跑 vs 使用 Groundwork 的核心对比点

- **默认直接改**：看到旧测试全绿，容易只加一处 `round()` 糊弄过去，漏掉重复 ID 冲突与输入顺序/负数工时校验。
- **启用 Groundwork**：先对齐冲突口径、查出两处根因并用 `verify_case.py` 客观裁判全部过关。

## 直接运行裁判脚本（初始状态应检出 2 处真实缺陷）

```bash
python3 examples/01-tool-project/verify_case.py
```
