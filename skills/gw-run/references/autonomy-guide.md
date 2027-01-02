# Groundwork v2.0 自治协议与 `.groundwork/policy.json` 指南

`.groundwork/policy.json` 是**完全可选**的渐进增强配置：
- 老项目没有该文件时，默认退化为 `supervised` 模式，100% 向后兼容 v1.x。
- 无论是否配置，以下 4 类受保护裁判区均由底座强制锁死，无法被 `policy.json` 解除：
  - `.groundwork/policy.json`
  - `.groundwork/verify_*.py`
  - `.agents/hooks.json`
  - `.github/workflows/**`

## 1. 三档模式旋钮

| `mode` | 行为 | 适用场景 |
| :--- | :--- | :--- |
| `auto` | 满足 3 条绿道铁标准且全门禁 + `gw-verifier` 全绿时，0 确认直接落盘（Git 本地 commit / 非 Git 快照落盘） | 已有稳定自动化测试、对账脚本或草稿校验器的成熟项目 |
| `supervised`（默认） | 走完执行、审计与 L2 验收，但保留在隔离分支或草稿快照态，等待用户批处理一键放行 | 存量项目初期、需要人工审美/复核的文档或中等风险变更 |
| `manual` | `/gw-run` 仅输出备料与体检结果，不自动改写任何文件 | 高敏医疗原件库、核心生产网络/服务器红道窗口 |

## 2. 绿道准入 3 条客观铁标准（`gw_protocol.py check-readiness`）

1. **确定性验真 + L2 裁判**：`verify_commands` 至少包含 1 条退出码确定的本地验真命令，且环境具备只读 `gw-verifier`。
2. **可一键回滚落盘驱动**：`landing.driver` 就绪（Git 仓库或非 Git 目录的互斥锁 + ≤50MB 目标级快照）且 `green_paths` 已划定范围。
3. **高危红线物理锁死**：存在合法 `schema: 1` 的 `policy.json`，已声明项目级 `red_paths` 或 `immutable_fingerprints`，且 `green_paths` 不与受保护裁判区冲突。

## 3. 全场景配置示例

### 示例 A：软件工具仓（Git 驱动）

```json
{
  "schema": 1,
  "mode": "auto",
  "green_paths": ["src/**", "tests/**"],
  "red_paths": ["deploy/**", ".env", "*.pem"],
  "immutable_fingerprints": [".env.example"],
  "verify_commands": ["python3 -B -m unittest discover -s tests -v"],
  "landing": {
    "driver": "auto",
    "remote_auto_merge": false,
    "max_files": 15,
    "max_lines": 500,
    "max_snapshot_mb": 50
  },
  "telemetry": true
}
```

### 示例 B：财务对账 / 对外草稿 / 档案目录（非 Git 目录驱动）

```json
{
  "schema": 1,
  "mode": "auto",
  "green_paths": ["drafts/**"],
  "red_paths": ["originals/**"],
  "immutable_fingerprints": ["originals/"],
  "verify_commands": ["python3 -B .groundwork/verify_draft.py"],
  "draft_markers": ["DRAFT ONLY - NOT SENT"],
  "landing": {
    "driver": "local",
    "remote_auto_merge": false,
    "max_files": 10,
    "max_lines": 400,
    "max_snapshot_mb": 50
  },
  "telemetry": true
}
```

## 4. 错误预算自动降级与跨项目进化（v2.0-beta）

- 可在 `.groundwork/policy.json` 中按需补充 `error_budget`（缺省自带安全默认值）：`max_revert_rate_pct: 20.0`（至少 3 次落盘后生效）、`max_consecutive_failures: 2`、`recovery_green_streak: 2`、`require_regression_test_on_unlock: true`。超限时自动输出 `effective_mode: "supervised"`（绝不改写原 `policy.json`），补齐回归测试并连续绿灯后自动解锁 `auto`；`run_halt` 永不扣预算。
- **开源 Git 仓私有控制面提示**：若不希望把 `.groundwork/policy.json` 提交到公开仓库，可将 `.groundwork/` 写入本机 `.git/info/exclude`，既保持 `git status` 洁净通过 `prepare`，又同样享受受保护裁判区 SHA-256 指纹锁。

## 5. 一键回滚、一屏摘要与摩擦聚类

```bash
# 查看项目准入状态、错误预算与脱敏备料快照
python3 -B scripts/gw_protocol.py check-readiness <project_dir>
python3 -B scripts/gw_protocol.py mise <project_dir>

# 一键回滚指定 run_id（Git 执行 revert，非 Git 恢复前置快照，并记录 human_revert）
python3 -B scripts/gw_land.py rollback <project_dir> --run-id <run_id>

# 查看本机跨项目脱敏一屏摘要与摩擦聚类（零路径、零业务原文、零云端上报）
python3 -B scripts/gw_ledger.py digest
python3 -B scripts/gw_evolve.py cluster
```
