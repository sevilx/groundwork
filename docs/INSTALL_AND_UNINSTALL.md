# 安装、停用、卸载与升级指南（全端完整手册）

本指南覆盖 **Antigravity CLI**、**Antigravity App**、**Antigravity IDE**、**项目级团队共享（兼容 Remote Agents）** 以及 **进阶模板残留清理** 的完整生命周期操作。

---

## 一、安装方式（4 选 1）

### 方式 1：Antigravity CLI 从 GitHub 一键安装（推荐，跨所有工作区生效）

```bash
# 从 GitHub 安装
agy plugin install https://github.com/sevilx/groundwork

# 验证安装状态与包含的 6 个技能 + 1 个只读子智能体 + 1 条条件规则 + 1 组零侵入条件状态钩子
agy plugin list
agy plugin list --json
```

安装完成后，插件自动解包至 `~/.gemini/config/plugins/groundwork/`，在 **Antigravity App**、**CLI** 与 **IDE** 中自动同步生效。

### 方式 2：从本地克隆目录安装（适合二次定制或离线环境）

```bash
git clone https://github.com/sevilx/groundwork.git
agy plugin validate --strict ./groundwork
agy plugin install ./groundwork
```

### 方式 3：项目级团队共享安装（随 Git 同步，自动兼容 Remote Agents）

如果你希望只在某个具体项目里启用、并锁定版本供团队成员和 Antigravity Remote Agents 使用：

```bash
# 在你的目标项目根目录执行
mkdir -p .agents/plugins
git clone --depth 1 https://github.com/sevilx/groundwork.git .agents/plugins/groundwork
rm -rf .agents/plugins/groundwork/.git
```

或者仅通过 `.agents/plugins.json` 指向仓库内共享子目录（详见 Antigravity `plugins.json` 文档）。

> **生产项目锁版本提示**：Antigravity 的加载优先级为 **工作区 `.agents/` 高于全局 `~/.gemini/config/`**。关键生产项目建议将沉淀出来的专属 `.agents/skills/` 与 `.agents/hooks.json` 提交到项目自身 Git 仓库，确保全局升级 Groundwork 时零影响。

### 方式 4：手动放置全局插件目录（无需 CLI 命令）

将仓库复制到 `~/.gemini/config/plugins/groundwork/`（保持 `plugin.json` 位于该目录根部）。若当前正处于 Antigravity CLI 会话中，输入 `/skills reload` 即可热加载。

---

## 二、验证安装是否生效

1. 在聊天框输入 `/`：应能看到 `/gw-align`、`/gw-reframe`、`/gw-pilot`、`/gw-untangle`、`/gw-verify`、`/gw-distill` 共 6 条技能命令。
2. 在 CLI 中运行 `agy agents`（或在 App 中打开 **Plugins > Installed > Groundwork > Agents**）：应能看到只读验收专家 `gw-verifier`。
3. 打开 **Antigravity App > Plugins > Installed > Groundwork**：页面顶部应显示 3 个可点击的中文开场引导按钮（`suggestedPrompts`）。
4. 在 CLI 中运行 `/hooks`（或在本仓库根目录执行 `agy plugin validate --strict --json .` 与 `node --test scripts/test_hooks.mjs`）：应能看到 `groundwork-state-hooks`（包含 `SessionStart` 与 `Stop` 两个跨平台 Node 条件钩子；保持 O(1) 顶层检查不扫全盘，支持 Monorepo 多工作区提示且在无 `.groundwork/state.md` 的普通工作区中零注入、零报错、零副作用）。

---

## 三、临时停用与恢复

不想删除文件、只想暂时关闭 Groundwork 时：

- **Antigravity CLI**：
  ```bash
  agy plugin disable groundwork
  # 需要时重新启用
  agy plugin enable groundwork
  ```
- **Antigravity App**：打开左侧 **Plugins > Installed** → 点击 `Groundwork` 右侧 **⋮** → 选择 **Disable / Enable**。

停用后，6 个技能、`gw-verifier`、条件规则与条件状态钩子全部暂停加载，不会占用任何上下文预算。

---

## 四、彻底卸载（无残留）

### 4.1 卸载主插件（不会误删你的任何项目业务数据）

- **通过 CLI 安装的**：
  ```bash
  agy plugin uninstall groundwork
  agy plugin list   # 确认 groundwork 已不在列表中
  ```
- **通过 Antigravity App**：打开 **Plugins > Installed** → 点击 `Groundwork` 右侧 **⋮** → **Uninstall**。
- **手动安装的全局插件**：
  ```bash
  rm -rf ~/.gemini/config/plugins/groundwork
  ```
- **项目级共享安装的**：
  ```bash
  rm -rf .agents/plugins/groundwork
  ```

### 4.2 按需清理进阶组件与工作区状态文件（可选）

卸载主插件后，你在各个具体项目里按需生成的以下文件会**默认安全保留**（防止误删历史决策记录）。如果你希望把某个项目彻底恢复到未接入状态，请人工核对后按需清理：

1. **清理项目状态与决策日志**：
   ```bash
   # 先确认里面没有仍需保留的业务裁定，再删除
   rm -rf <你的项目目录>/.groundwork
   ```
2. **清理按项目安装的安全钩子**：
   ```bash
   rm -f <你的项目目录>/.agents/hooks.json <你的项目目录>/.agents/scripts/guard_example.py
   ```
3. **清理在 Antigravity App 中创建的后台 Sidecar 自动化任务**：
   - 先在 App 左侧 **Automations** 页面停用对应任务；
   - 再删除对应配置目录：
     ```bash
     rm -rf ~/.gemini/config/sidecars/<你的自动化任务ID>
     ```
4. **清理经 `/gw-distill` 沉淀的自定义项目技能**（如不再需要）：
   ```bash
   rm -rf <你的项目目录>/.agents/skills/<技能名>
   ```
5. **可选清理系统临时目录中的会话基线缓存**：`SessionStart` 钩子仅在接入 Groundwork 的项目中向系统临时目录 `groundwork-hook-state/` 写入轻量的 SHA-256 基线 JSON（超 24 小时自动惰性清理）；卸载后亦可随时手动删除该临时目录。

---

## 五、升级与安全回滚

### 全局安装升级到最新版

```bash
agy plugin uninstall groundwork
agy plugin install https://github.com/sevilx/groundwork
```

### 项目级锁版本原地小步升级与多仓只读版本巡检（`.agents/plugins/groundwork/`）

如果你的生产仓库采用了「方式 3（项目级锁版本镜像）」，推荐使用仓库自带的纯标准库脚本 `scripts/sync_to_project.py`：
- **单仓同步**：自动排除 `.git`、`__pycache__`、`.tmp`、`dist` 与 `.groundwork-deny.local`，展示版本变化，并只读扫描业务仓内引用旧版本号的精确 `文件:行号` 供人工核对（**绝不自动篡改业务文件**）；
- **多仓只读版本巡检（`--check-list`）**：读取你本机私有清单文件（每行一个项目路径，支持 `#` 注释与空行，**切勿提交入 Git**），一次性输出各项目锁版本 vs 当前插件版本对照表（**严格只读，显式拒绝与 `--apply` 同用，严禁批量自动覆写**）。

```bash
# 0. 可选：只读巡检本机多个锁版本仓库（严禁将私有清单提交入 Git）
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/sync_to_project.py --check-list ~/my-groundwork-repos.txt

# 1. 对需要升级的单个仓库先做只读预演（默认 dry-run，不写任何文件）
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/sync_to_project.py /path/to/your-project

# 2. 确认版本号变化与旧版本引用提示后，加 --apply 正式镜像该单仓
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/sync_to_project.py /path/to/your-project --apply
```

### 回滚到指定历史版本（Git Tag）

```bash
git clone --branch v1.4.0 --depth 1 https://github.com/sevilx/groundwork.git /tmp/groundwork-v1.4.0
agy plugin uninstall groundwork
agy plugin install /tmp/groundwork-v1.4.0
```
