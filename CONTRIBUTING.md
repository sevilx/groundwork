# 参与贡献（Contributing to Groundwork）

欢迎通过 Issue 或 Pull Request 一起打磨 **Groundwork**（中文或英文均可）。

## 核心贡献原则

1. **纯净 Antigravity 原生**：所有组件遵守 Antigravity 官方插件规范，不硬编码任何具体模型名称或版本号。
2. **先减后加（No-Prose 原则）**：新增规则前先过「短命层 vs 长命层」三道试金石（见 `docs/EVOLUTION.md`）。能用程序校验或钩子拦住的约束，不写成长篇说明。
3. **100% 脱敏与虚构数据**：提交的示例、演练场和 Prompt 案例严禁包含任何真实姓名、公网 IP、域名、MAC 地址、密钥或真实隐私数据（网络示例请使用 RFC 5737 测试网段 `192.0.2.0/24` / `198.51.100.0/24` / `203.0.113.0/24` 与局部测试 MAC `02:00:00:...`）。
4. **保持预算克制**：单份 `SKILL.md` 建议控制在 100 行以内、严禁超过 24 KB，细枝末节请下沉至 `references/`。

## 本地验证清单（提交 PR 前必跑）

```bash
python3 scripts/validate.py
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

若本机安装了 Antigravity CLI，建议再执行一次官方严格校验：

```bash
agy plugin validate --strict .
```

## 行为与溯源规范

如借鉴了上游开源方法论或社区灵感，请在对应文件末尾的 `## 来源` 处写明出处与授权信息。
