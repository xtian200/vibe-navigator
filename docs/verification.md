# 两条案例的执行与复测

[仓库首页](../README.md) · [案例 A](../examples/cards/README.md) · [案例 B](../examples/library/README.md) · [浏览器原始记录](browser-results.json)

2026-12-29 UTC 在 Windows 11、Python 3.13.5、SQLite 3.45.3 和 Node 24.11.1 上执行。使用虚构项目、隔离样本与真实程序。下列数字分别统计，未经真人受试或第三方认证。GitHub 热度是当天快照，详见 [A 的调研记录](../examples/cards/project/research.md)和 [B 的调研记录](../examples/library/project/research.md)。

| 层次 | 实际检查 | 结果 |
|---|---|---|
| Skill 主体 | 从已验证包提取，核对文件内容、格式和本地链接 | 14 个运行文件。不含案例、截图、答卷和浏览器依赖。 |
| 证据回放 | 两条路线共 19 个节点，每次先预览再保存，不变时重复保存 | 每次展示 00–06，19 次有效变化。未提交的状态不采用问卷回答。 |
| 问卷交接 | 两个临时项目从 5 项预填开始，用 Chrome 确认、补充、提交，按本轮校验结果读取 | 2/2 通过。每次 6 项可核。另行走手动入口，暂缓 1 项后提交，真实报表相应变为 5 项。 |
| 自测卡候选 | 固定提交，桌面浏览器首次断网 | 3 个环境均出现启动失败。未验证候选做题能力。 |
| 自写单页 | 从题目到错题重练、纠错和刷新 | 首次验收发现隐藏标题问题。修正后 7 组通过，仍待学生体验。 |
| 迁移工具 | sqlite-utils 3.38 与 4.4，分两个环境做同样的字段改名 | 两次退出码均为 0，写入探针结果不同。 |
| 借阅台账 | v2 八项，v3 再运行原八项和两项新增检查 | 第二版 8/8，第三版 10/10。没有在真实库上运行。 |
| 回放页 | 逐条切换两案例，对照 19 份原文、全表、变化行和每次两个行动方向 | 7 组通过。无效位置可以恢复，刷新、前进后退保留节点。 |

## 先用标准库验证

从仓库根运行。需要 Python 3.10+，如系统命令为 `python3`，可替换下方的 `python`。不要使用关闭断言的 `-O` 参数。

```sh
python -B -X utf8 tools/demo.py verify
python -B -X utf8 tools/build_tour.py
python -B -X utf8 examples/library/project/checks.py v2
python -B -X utf8 examples/library/project/checks.py v3
```

[demo.py](../tools/demo.py)只在新建练习目录或临时目录中写入。`verify` 验证证据登记逻辑与关键状态，不联网、不启动问卷或重新进行候选调研。[stories.py](../tools/stories.py)提供案例的判断、来源和范围，运行时仍由 Skill 的报表程序核验原文并计算状态。`build_tour.py` 逐字核对回放与原记录。后两条命令重新在内存中执行数据库测试。

## 使用真实浏览器检查

依赖只用于示例。准备可用的桌面 Chrome、Node.js 20+ 和 npm，然后在仓库根执行。安装阶段需要联网。测试使用固定版本的 Playwright 与 axe-core。

```sh
npm ci --ignore-scripts
npx playwright install firefox webkit
python -B -X utf8 tools/demo.py verify --browser
npm test
```

`verify --browser` 仅在新建的两个临时项目中通过 Chrome 提交合成问卷。它逐字比较本轮 19 张报表与归档。`npm test` 运行[浏览器任务](../tools/browser.cjs)，写入独立的 `test-results/both-随机值/`，不会更新已归档的原始记录。可用 `npm run test:cards` 或 `npm run test:tour` 分开运行。

本次浏览器矩阵为 Chrome 159.0.8154.113 的 1440、375、320，Firefox 162.0.1 的 1440、320，Playwright WebKit 27.2 的 1440、375。宽度单位为 CSS 像素，320 用于 1280 像素在 400% 缩放下的等效回流。触控使用事件模拟。真实手机、Safari、输入法、读屏与受试者反应均未验证。以下截图为整页，尺寸和步骤由 JSON 记录，仓库保存其中的代表性页面。

| 检查项 | 状态 | 观察与依据 |
|---|---|---|
| 可访问名称门禁 | pass | 自测卡 56 次、回放 63 次 axe 扫描，无报告违规，包括 critical 和 serious。共 764 次可见按钮文字与可访问名称核对，未见不匹配。[数据](browser-results.json) |
| 错误恢复门禁 | pass | 自测卡 5 种错填在每组中均[保留原文并提示](cards-error.png)，修正后[做完两题](cards-recover.png)。回放遇到[无效位置](tour-error.png)，点击恢复再到[第二条](tour-recover.png)。未见新增运行时错误。 |
| 存储 | pass | 自测卡刷新回样题。回放仅将选中位置放入 URL 片段。两个演示页测试结束时 localStorage 和 sessionStorage 为空。此项不含独立的项目问卷。 |
| 键盘与焦点 | pass | 自测卡检查 70 个焦点位置，回放页 36 个，均有轮廓且中心未被遮挡。可从[第一题](cards-answer.png)走到[待练列表](cards-review.png)。 |
| 窄屏及触控 | pass | 7 组视口分别测两页。未见整页横向溢出、按钮小于 24 CSS 像素或主要控件横向裁切。[窄屏回放](tour-mobile.png) |
| 只读保护 | pass | 两个页面测试前后的文件摘要一致。两页均无对外请求，无未处理页面错误和控制台错误。另跑的第三方候选有预期的外部资源失败。 |
| 业务回归 | pass | 各组均核对 19 份报表，含[上游启动失败](tour-cards.png)和[撤回过期结论](tour-library.png)。自测卡重练只出现第一题。 |
| 外观调节 | not applicable | 两个演示页面均无调节选项。 |
| 真实体验 | unverified | 未招募学生或管理员，无法据此判断理解负担或满意度。 |

探索时修正了标题层级、窄屏切换的更新时序和未注明分母的移动布局。测试脚本也分开定位当前正文与辅助播报区，跨浏览器通过选中项读取下拉框。正式结果使用修正后的同一套检查。自动扫描只覆盖部分无障碍要求。

## 可选的第三方行为复核

这些步骤独立于安装 Skill 和阅读回放。需要网络取得候选或依赖。试验限于虚构内容，未把第三方项目源码和运行环境装入本仓库。

### A · 固定原始文件，首次断网

在准备好浏览器的仓库根执行。选择新的空目录检出，已存在时换一个目录名。检查脚本会比对入口内容，自动阻止外部请求，并核对三个浏览器中的根节点、可见正文和按钮。

```sh
git clone https://github.com/adCBueno/flashcards.git bench/flashlearn
git -C bench/flashlearn checkout --detach 6a4f234671b49bda9269018ee13fed67df34b010
node examples/cards/probe.cjs bench/flashlearn/index.html
```

验证脚本退出成功代表重现了[预先记录的失败](../examples/cards/project/trial.md)。候选的离线使用条件仍然未满足。此处不涉及在线功能评价。

### B · 比较两个 SQLite 发行版

下例使用 Windows PowerShell。macOS 或 Linux 将 `Scripts/python.exe` 换成 `bin/python`。两次试验都使用新临时数据库。

```powershell
python -m venv bench/sql338
python -m venv bench/sql44
./bench/sql338/Scripts/python.exe -m pip install --only-binary=:all: sqlite-utils==3.38
./bench/sql44/Scripts/python.exe -m pip install --only-binary=:all: sqlite-utils==4.4
./bench/sql338/Scripts/python.exe -X utf8 examples/library/probe.py
./bench/sql44/Scripts/python.exe -X utf8 examples/library/probe.py
```

[复现代码](../examples/library/probe.py)比较原数据、变更后的建表语句以及三种写入结果。见[实际对照](../examples/library/project/trial.md)和[维护者的变更说明](https://github.com/simonw/sqlite-utils/blob/4.4/docs/changelog.rst#L124)。不要在生产数据库上用本例验证。

## 其他方法依据

本地自动化使用 [Playwright 用户可见行为与隔离建议](https://playwright.dev/docs/best-practices)、[无障碍检查说明](https://playwright.dev/docs/accessibility-testing)及 [WCAG 2.2](https://www.w3.org/TR/WCAG22/) 的键盘、焦点、回流与目标大小要求。没有做完整 WCAG 等级评定。
