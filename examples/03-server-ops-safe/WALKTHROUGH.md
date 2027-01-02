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
PYTHONDONTWRITEBYTECODE=1 python3 -B examples/03-server-ops-safe/verify_case.py
```

## 沙盒外宿主机项「双栏合议总评」输出范例

当项目涉及沙盒外路径（如宿主机 `/etc/wireguard/` 或 `~/.ssh/authorized_keys`）时，严格按双栏分列，绝不冒充 `gw-verifier` 已访问外部路径：

- **情况 A：仓内全绿，且主会话已完成宿主机只读补证（附命令/退出码/时间戳，可选导出至 `/tmp/gw_host_evidence.json`）**
  > 首行合议头：`L2 沙盒内总评：通过（外部项：主会话已补证通过）`

  | 验收项 | `L2 (gw-verifier)` | `主会话只读补证` | 证据摘要 |
  | :--- | :--- | :--- | :--- |
  | 仓内 Compose 与回滚脚本校验 | `通过` | — | `verify_case.py` 退出码 `0` |
  | 宿主机 `/etc/wireguard/` 权限为 `600` | `未验证（沙盒外路径不可访问）` | `通过` | `stat -c "%a %n"` 退出码 `0`（`600`，`2027-01-02 10:00`） |

- **情况 B：仓内全绿，但宿主机外部关键项尚未补证**
  > 首行合议头：`总评：待补证`（两栏均为 `未验证`，严禁提前改写为 `通过`）
