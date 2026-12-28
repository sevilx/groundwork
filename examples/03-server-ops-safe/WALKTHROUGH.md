# 演练场 03 · 云服务器安全运维变更闭环（10 分钟跟跑）

> **模拟场景**：准备把一个内部 Web 服务部署到云服务器，一份草率生成的 `compose.proposed.yml` 里混进了公网端口暴露、明文密钥和缺失健康检查。

## 快速体验步骤（直接复制以下 Prompt）

1. **变更前安全对齐与风险定级（`/gw-align`）**：
   > 用 `/gw-align` 审阅 `examples/03-server-ops-safe/change_request.md` 和 `compose.proposed.yml`，标明动作可逆性等级、安全红线和必须具备的回滚预案，先不直接改配置。
2. **修复配置并补齐回滚与探针计划（执行阶段）**：
   > 按 `.groundwork/state.md` 的安全红线生成修正版 `outputs/compose.safe.yml` 和填写好的 `outputs/rollback_plan.md`：移除公网 `ports:`、改用内网反代网络、移除明文密钥、增加 `healthcheck` 与明确回滚命令。
3. **独立只读正反双向验收（`/gw-verify` L2）**：
   > 用 `/gw-verify` 委派 `gw-verifier` 运行 `python3 examples/03-server-ops-safe/verify_case.py --compose outputs/compose.safe.yml --rollback outputs/rollback_plan.md`，核验安全边界与回滚就绪度。

## 直接运行裁判脚本（默认检查 `compose.proposed.yml` 应检出 3 处高危违规）

```bash
python3 examples/03-server-ops-safe/verify_case.py
```
