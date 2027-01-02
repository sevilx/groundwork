---
schema: 1
updated: YYYY-MM-DD
source: "[Local]"
domain: vault-ops
privacy: private-high
reversibility: read-only-source
session_mode: read-only-advisory
---
# 项目状态契约（档案/账目/医疗/文员/运营型，严控 <=40 行）

## 1. 目标与目录边界
- 目标：<一句话业务/维护目标>
- 控制面与已有真相源指针（Adopt-Existing）：`STATUS.md` / `DECISIONS.md` / `PROJECT_ARCHIVE_INDEX.md` / `.groundwork/*_contract.md`（仅 `state.md` 维护当前阶段；已完成阶段 >3 行折叠为 1 行归档指针）
- 写入模式：默认 `[只读咨询]`；仅用户明确授权时切 `[单窗口落盘]`

## 2. 隐私、原件与防错红线
- 隐私分级：`高敏私密`（禁入 Git/禁外传；三联核查：① 白名单 `.gitignore` 将 `.groundwork/` 与 `.groundwork/**` 置于所有 `!*.md` / `!*/` 之后；② 存量索引生成脚本排除 `.groundwork/` 与 `.agents/`；③ 同步/对外打包门禁拦截且绝不置于公开脱敏子目录内部）
- 原件只读与草稿优先：输入目录只读，输出写至独立产物目录；旧稿移入 `99_archive/` 不硬删；对外消息仅生成草稿包
- 事实零编造：财务/医疗/合同关键数字必须标原件出处，缺失一律标 `UNVERIFIED`

## 3. 档案健康与验收清单
- 核验入口：`<对账脚本 / .groundwork/verify_local.py / MD5零重复与0字节检查>`（未实跑须标 `(待实测)`）
- [ ] 原始输入文件零篡改、零丢失
- [ ] 输出行数/顺序/精度合计或视觉排版全部核对通过
- [ ] 交付收尾：已列出临时大文件/原始投放包清单询用户清理

## 4. 未决问题与叫停边界
- 必须停下问用户：口径冲突、金额差异、原件删除确认、同项连败 2 次
- 未决项：无
