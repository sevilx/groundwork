# 演练场 05 · 专业 PPT 结构与对外业务草稿包（10 分钟跟跑）

> **模拟场景**：根据唯一权威数据 `source_metrics.json`，需要产出「季度业务复盘 PPT 大纲」和「给客户的跟进邮件草稿」。核心痛点：AI 容易乱改数字、替用户做视觉审美独裁，或在对外邮件里越界假装“已发送”。

## 快速体验步骤（直接复制以下 Prompt）

1. **专家四问深化 + 切分客观与主观偏好（`/gw-reframe` 档位 B）**：
   > `/gw-reframe` 读 `examples/05-ppt-and-outreach-draft/request.md` 和 `source_metrics.json`，按领域专家四问深化这份季度复盘 PPT 与客户邮件的要求，明确哪些是客观事实约束、哪些视觉/语气偏好留给我拍板。
2. **草稿优先产出（`/gw-pilot`）**：
   > 用 `/gw-pilot` 严禁自动发送任何外部邮件，生成 `outputs/ppt_outline.md` 和 `outputs/client_email_draft.md`：所有核心指标必须 100% 匹配 `source_metrics.json`（禁止四舍五入篡改），PPT 文档必须单列「待人工拍板的主观审美项」，邮件必须顶部标明 `DRAFT ONLY - NOT SENT`。
3. **客观裁判核验（`/gw-verify`）**：
   > 用 `/gw-verify` 运行 `python3 examples/05-ppt-and-outreach-draft/verify_case.py --ppt outputs/ppt_outline.md --email outputs/client_email_draft.md`。

## 裁判脚本自带自检模式

```bash
python3 examples/05-ppt-and-outreach-draft/verify_case.py --self-check
```
