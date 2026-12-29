# 演练场 07 · 星海贸易（StarSea Trading）存量台账与历史文档库治理

> **100% 虚构脱敏演练素材**：模拟一个已经运行一年、刚刚做过目录重组的存量台账库，配套 [新手保姆级端到端实战指南](../../docs/END_TO_END_GUIDE.md) 全流程跟跑使用。

## 当前存量目录一览

- `STATUS.md`：封账状态快照（含期初资金 `100,000.00 USD`、2 笔在途与禁写「用户专属备注列」红线）。
- `DECISIONS_bloated.md`：经历多轮叠加的冗长决策文档，混有目录重组前残留的 `legacy_docs/` 死链与重复口水规则。
- `data/ledger_sample.csv`：**只读原件样本**（9 条虚构贸易流水，含「状态文本列」「用户专属备注列」及 1 条缺失汇率记录）。
- `tools/generate_report.py`：历史遗留脚本，暗藏 **2 处经典存量暗雷**：
  1. `ROOT = Path(__file__).resolve().parents[2]` 错层路径导致越界写到上级父目录；
  2. 静默返回 `EXIT=0` 的假绿灯校验函数。
- `WALKTHROUGH.md`：15 分钟逐步跟跑剧本（每步标明「新开窗口 / 留原窗口」与切步信号）。
- `verify_case.py`：纯 Python 标准库客观验收裁判。

## 快速检查演练场初始暗雷

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B examples/07-legacy-ledger-governance/verify_case.py --self-check
```
