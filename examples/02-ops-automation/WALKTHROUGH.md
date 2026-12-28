# 演练场 02 · 账目/订单数据对账核算与旧 SOP 瘦身（10 分钟跟跑）

> **模拟场景**：每月收到一份含重复行、同单号不同金额、混合日期和乱序的账目 CSV，配有一份互相打架的会议纪要和一份冗长口水版 `old_sop.md`。

## 快速体验步骤（直接复制以下 Prompt）

1. **排盲区与锁定财务口径（`/gw-align`）**：
   > 用 `/gw-align` 读 `examples/02-ops-automation/orders_raw.csv` 和 `meeting_notes.md`，找出口径冲突和自动化盲区，逐个问我确认后写入 `.groundwork/state.md`（原件只读，输出写到 `outputs/`）。
2. **现成工具最小试跑（`/gw-pilot`）**：
   > 用 `/gw-pilot` 保持 `orders_raw.csv` 只读不改动，写一个纯 Python 标准库小脚本生成 `outputs/orders_clean.csv` 和 `outputs/anomalies.csv`：保留表头与首次出现顺序，仅删完全相同的重复行，把「同单号不同金额」与「异常日期/缺金额」隔离进异常表。
3. **程序裁判核验（`/gw-verify`）**：
   > 用 `/gw-verify` 运行 `python3 examples/02-ops-automation/verify_case.py --clean outputs/orders_clean.csv --anomalies outputs/anomalies.csv`，逐项检查行数、行序、隔离项与高精度金额合计。
4. **给冗长旧 SOP 瘦身（`/gw-distill`）**：
   > `/gw-distill` 审计 `examples/02-ops-automation/old_sop.md`，把能用对账脚本自动检查的条目挑出来，其余精简为可执行规范并沉淀到项目 `.agents/skills/`。

## 裁判脚本自带自检模式

```bash
python3 examples/02-ops-automation/verify_case.py --self-check
```
