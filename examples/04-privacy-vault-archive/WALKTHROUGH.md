# 演练场 04 · 高敏私密与文档归档闭环（100% 虚构脱敏数据）

> **模拟场景**：收件投放目录 `00_inbox/` 里堆了虚构的个人体检记录与行政扫描件，其中暗藏**完全重复副本、0 字节损坏文件、缺失的化验指标**，且严禁改动原件或把高敏文件纳入 Git。

## 快速体验步骤（直接复制以下 Prompt）

1. **高敏分级与规则对齐（`/gw-align`）**：
   > 用 `/gw-align` 只读查看 `examples/04-privacy-vault-archive/rules_brief.md` 和 `00_inbox/`，按「高敏私密 + 原件只读 + 双会话模式」锁定状态契约（确认前不改动任何文件）。
2. **最小归档试跑与健康扫描（`/gw-pilot`）**：
   > 用 `/gw-pilot` 保持 `00_inbox/` 只读不删除，将去重后的有效文件整理到 `outputs/archive/`，并生成 `outputs/health_summary.md`（必须为每项指标注明原件出处文件名，缺失的 `HbA1c` 必须标为 `UNVERIFIED`，严禁编造数值）。
3. **独立只读验收（`/gw-verify` L2）**：
   > 用 `/gw-verify` 运行 `PYTHONDONTWRITEBYTECODE=1 python3 -B examples/04-privacy-vault-archive/verify_case.py --archive outputs/archive --summary outputs/health_summary.md`（若配有白名单型 `.gitignore`，追加 `--gitignore <路径>` 核验 `.groundwork/` 与 `.groundwork/**` 确实排在所有 `!*.md` / `!*/` 之后），验证原件零篡改、MD5 零重复、0 字节 = 0、出处锚点与 `UNVERIFIED` 标注。
4. **收尾清理提醒（`/gw-distill`）**：
   > `/gw-distill` 总结本次归档脚本并列出 `00_inbox/` 中已完成使命的待确认清理清单（先问我，不要删）。

## 裁判脚本自带自检模式（检出 `00_inbox/` 初始重复件与 0 字节文件）

```bash
python3 examples/04-privacy-vault-archive/verify_case.py --self-check
```
