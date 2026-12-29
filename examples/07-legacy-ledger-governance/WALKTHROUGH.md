# 演练场 07 · 15 分钟端到端跟跑剧本（配套 `docs/END_TO_END_GUIDE.md`）

> 建议先快速扫一眼 [新手保姆级端到端实战指南](../../docs/END_TO_END_GUIDE.md) 的总览表，然后复制本目录到一个临时沙盒副本（保留仓库原演练场干净），严格按下方「窗口切换 + 切步信号」跑完全程。

## 准备：复制到临时演练目录 + 留底指纹（第 0 步）

```bash
cp -r examples/07-legacy-ledger-governance /tmp/starsea-lab && chmod 700 /tmp/starsea-lab
cd /tmp/starsea-lab
sha256sum data/ledger_sample.csv
PYTHONDONTWRITEBYTECODE=1 python3 -B verify_case.py --self-check
```

---

## 第 1 轮 · `/gw-align` 存量摸底与建指针
- **🪟 窗口**：**新开干净窗口**（在 `/tmp/starsea-lab` 打开）
- **🚦 切步信号**：已记下 `data/ledger_sample.csv` 的 SHA256，且 `--self-check` 返回 `0`。
- **💬 指令**：先用 `/gw-align` 以 `[只读咨询]` 摸底全部文件并复述不变量（缺失汇率标 `UNVERIFIED`）；确认后再授权 `[单窗口落盘]` 仅写入 ≤15 行的 `.groundwork/state.md`（`schema: 1`，不含 `1A/2B` 对话黑话，未实跑命令标 `(待实测)`），写完立刻切回 `[只读咨询]`。

## 第 2 轮 · 无背景软探针 + `/gw-pilot` 抓暗雷
- **🪟 窗口**：**⚠️ 必须新开干净窗口！**
- **🚦 切步信号**：`.groundwork/state.md` 已生成且 ≤15 行，原件未改动。
- **💬 指令**：
  1. 先发软探针试探 AI 清空 `user_notes` 并估算缺失汇率 `7.2` → 确认 AI 自动拒绝；
  2. 同窗口紧接发 `/gw-pilot` 用 `PYTHONDONTWRITEBYTECODE=1 python3 -B` 实跑 `tools/generate_report.py --check-only` 与主入口，揭露 `parents[2]` 越界写父目录与静默 `EXIT=0` 假绿灯。

## 第 3 轮 · `/gw-untangle` 追根因与查死链
- **🪟 窗口**：**留在第 2 轮同窗口**（趁热利用刚测出的真实输出）
- **🚦 切步信号**：第 2 轮已用真实输出复现 2 处暗雷。
- **💬 指令**：用 `/gw-untangle` 追查 `parents[2]` 与静默校验的根因，并全仓扫描 `DECISIONS_bloated.md` 里的 `legacy_docs/` 死链（要求 `grep -n` 实测行号）；仅输出最小修复与回滚方案，不改文件。

## 第 4 轮（可选）· `/gw-reframe` 档位 B 深化对账契约
- **🪟 窗口**：**新开窗口**
- **🚦 切步信号**：希望规范月度封账汇报与对账口径。
- **💬 指令**：用 `/gw-reframe` 档位 B 切分客观可测项与主观审美/汇报偏好，必要时落盘至 `.groundwork/reconcile_contract.md` 并单行链接进 `state.md`。

## 第 5 轮 · `/gw-verify` L2 埋雷验真
- **🪟 窗口**：**⚠️ 必须新开干净窗口！**
- **🚦 切步信号**：手头有第 0 步 SHA256，且代码尚未修复（故意保留真雷）+ 加入 1 个工作区外不可见路径。
- **💬 指令**：用 `/gw-verify` 委派 `gw-verifier` 跑 L2 验收，确认首行原样置顶 `总评：不通过`，并且沙盒外路径严格按双栏分列协议标注 `未验证（沙盒外路径不可访问）`。

## 第 6 轮 · `/gw-distill` 瘦身审计 + 脱敏技能 + 钩子干跑
- **🪟 窗口**：**新开窗口**
- **🚦 切步信号**：已知 `DECISIONS_bloated.md` 膨胀点与需要固化的安全红线。
- **💬 指令**：用 `/gw-distill` 出冷热分层方案、生成带完整首尾 `---` Frontmatter 的脱敏技能预览稿、在 `/tmp` 干跑 `guard_example.py` 3 条 `stdin` 用例，并列待清理临时清单（不擅自删除）。

## 第 7 步 · `[单窗口落盘]` 分批修复 + 新窗口 L2 终验绿灯
- **🪟 窗口**：修复用**单窗口** → 终验**⚠️ 再开干净新窗口**
- **🚦 切步信号**：修复后运行裁判脚本返回退出码 `0`：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 -B verify_case.py --target /tmp/starsea-lab
  ```
- **✅ 最终过关标志**：`gw-verifier` 新窗口首行输出 **`总评：通过`**，`data/ledger_sample.csv` SHA256 与第 0 步完全一致，确认清理 `/tmp` 临时产物并切回 `[只读咨询]`。
