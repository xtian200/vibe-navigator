# Vibe Navigator · 项目工作流导航

一个给 Codex 用的中文 Skill。每次调用，先看项目画像和六个阶段的完整进度，再看证据、风险、可选方向和理由。可以从需求开始，也可以拿着已经写好的代码从中途接入。

**[下载 Skill](https://github.com/xtian200/vibe-navigator/releases/latest/download/vibe-navigator.zip)**　·　**[下载两个案例的离线回放](https://github.com/xtian200/vibe-navigator/releases/latest/download/vibe-navigator-tour.html)**　·　[安装说明](#安装到-codex)　·　[验证和复测](docs/verification.md)

> 复现材料已经 5/5，为什么还写着「启动失败」？

![Vibe Navigator 显示离线自测卡的完整七行报表，复现材料为 5/5，但首次断网打开没有操作界面](docs/tour-cards.png)

上图来自案例 A。对象、环境、运行结果、差距和受阻原因都已查清，所以是 5/5。三种浏览器都没能在首次断网时进入学习界面，所以结论仍是**启动失败，未复现，功能未验证**。

## 先看两个完整案例

| 从哪里开始 | 值得看的一刻 | 可以亲手验证 |
|---|---|---|
| [A · 从备课纪要到离线自测卡](examples/cards/README.md) | [候选试跑失败](examples/cards/reports/04.md)后独立开发。[技术测试通过](examples/cards/reports/09.md)，学生体验仍是待验。 | [下载单页应用](https://github.com/xtian200/vibe-navigator/releases/latest/download/cards.html)，用三道题只重练第一题。 |
| [B · 接手旧版借阅台账](examples/library/README.md) | [第二版通过](examples/library/reports/07.md)之后[新增遗失状态](examples/library/reports/08.md)，验收从 5/5 回落到 1/5。[第三版复测](examples/library/reports/10.md)才恢复。 | 在内存副本对照旧查询、错误值、升级中断和重试。 |

[离线回放页](https://github.com/xtian200/vibe-navigator/releases/latest/download/vibe-navigator-tour.html)下载后用浏览器打开，无需安装。19 个节点都能直接跳转，每个节点包含完整报表、变化标记、可选方向和原始判断依据。两个案例的角色和输入为虚构样本。报表、候选试跑与程序测试实际执行，案例中的证据归类由作者预先给出。

## 安装到 Codex

日常使用需要 Python 3.10 或更新版本。安装方式任选一种。

**从 GitHub 安装。** 如果 Codex 有 `$skill-installer`，可以直接在对话中输入以下请求。

```text
$skill-installer 请从 https://github.com/xtian200/vibe-navigator/tree/main/skills/vibe-navigator 安装 vibe-navigator。
```

**手动安装。** 下载 [vibe-navigator.zip](https://github.com/xtian200/vibe-navigator/releases/latest/download/vibe-navigator.zip)，将里面的整个 `vibe-navigator` 文件夹放入技能目录，保留同级的 `agents`、`references` 和 `scripts`。已安装过同名版本时，先把原目录备份到技能目录以外。

| 环境 | 安装后的入口 |
|---|---|
| Windows | `%USERPROFILE%\.codex\skills\vibe-navigator\SKILL.md` |
| macOS / Linux | `~/.codex/skills/vibe-navigator/SKILL.md` |
| 自定义 Codex 目录 | `$CODEX_HOME/skills/vibe-navigator/SKILL.md` |

打开实际项目目录，新建 Codex 对话。若技能列表还没刷新，重启 Codex。日常调用无需安装 Node 或浏览器测试依赖。

## 怎样用

**首次接入。** 让 Agent 阅读现有材料、生成画像问卷，同时盘点其他阶段。

```text
$vibe-navigator 接入当前项目。需求可能散落在会议纪要里。
生成本地问卷并标注预填来源，先给我完整进度表和可选方向。先别改应用代码。
```

**已有项目。** 只读盘点，不生成问卷或文件。

```text
$vibe-navigator 只读检查，别启动服务。哪些功能确实跑过，
哪些只有实现或测试计划？找出两个最值得我核对的地方，分别解释原因。
```

**需求变化。** 指明变动，保留未受影响的记录。

```text
$vibe-navigator 上一版已能登记借出和维修，现在还要支持遗失。
检查哪些旧结论还能沿用，哪些要复测。先给全表，再列选择，暂不执行迁移。
```

## 一份报表里有什么

| 阶段 | 主要问题 | 关键依据 |
|---|---|---|
| 00 项目画像 | 哪些情况适用于这个项目？ | [上半区确认有来源的答案，下半区补充](examples/cards/reports/prefill.png)。未答保持未知。 |
| 01 需求 | 谁要在什么场景完成什么，如何验收？ | 原始决定、范围、关键流程、成功标准。 |
| 02 开源调研 | 有哪些相似方案，为什么值得继续查？ | 检索日期、候选、GitHub Stars 与 Forks、维护记录、许可和适用性。 |
| 03 复现与差距 | 哪一步真的跑通了？ | 固定版本、环境、复现操作、结果与差距。无适用候选需有调研依据。 |
| 04 技术选型与开发方案 | 方案怎样应对已知风险？ | 交付条件、技术取舍、数据演进、依赖、故障与恢复路径。 |
| 05 实现 | 哪些行为已接入实际入口？ | 代码位置、调用关系、产物与已知偏差。 |
| 06 测试与验收 | 实测了什么，还有哪些限制？ | 执行数、预期与实际、修正前后结果、真实体验反馈。 |

每个阶段有 4 个核心必要项与 3 个条件项，详见[逐项判据](skills/vibe-navigator/references/stages.md)。尚未判定的条件单列。一个原件可以支持多个检查点。文件名不同不影响查证，空标题、待填模板和计划里的 PASS 都不能代替实质材料。

### 问卷与文档放在哪里

- 问卷和答卷保存在当前项目的 `工作流/` 目录。本机接收程序只监听 `127.0.0.1`。填写时保持接收程序运行，中断后可继续同一轮。只有当轮已提交、可读且通过校验后，Agent 才能采用回答。
- 浏览器可能保留草稿和回执预览。共用电脑上请留意本地存储。不要把实际项目的问卷、答卷或整份 `工作流/` 目录公开。建议将此目录加入对应项目的 `.gitignore`。
- `当前进度.md` 每次呈现全貌，`历史/` 只追加有效变化，`标准产物/` 按需生成带出处的原文摘录。没有可用内容不建空文档。原件与人工编辑受保护。
- Agent 负责语境、否定和例外的判断。脚本校验引用、范围与状态。仅运行报表命令会复查已登记的证据，发现新材料仍需阅读项目。阶段顺序不限制下一步选择，普通盘点不会自动联网、部署或做数据迁移。

## 在本地试一段流程

下载[完整仓库](https://github.com/xtian200/vibe-navigator/archive/refs/heads/main.zip)并解压，在仓库根执行。以下三条命令彼此独立。

```sh
python tools/demo.py cards --form
python tools/demo.py library --step 8
python tools/demo.py verify
```

第一条在新练习目录生成真实问卷，按终端提示打开并手动提交。第二条停在追加需求的时刻。第三条用临时副本校验两条案例的阶段变化。未使用 `--form` 的普通回放不代填问卷。该模式只重放已登记的材料，浏览器和数据库实测有[单独命令](docs/verification.md)。

[技能入口](skills/vibe-navigator/SKILL.md) · [问卷规则](skills/vibe-navigator/references/intake.md) · [报表协议](skills/vibe-navigator/references/reporting.md) · [工程风险](skills/vibe-navigator/references/risks.md) · [GitHub 上游实证](skills/vibe-navigator/references/cases.md)
