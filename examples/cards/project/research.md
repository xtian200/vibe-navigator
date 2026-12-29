# 谁能在没联网的第一节课上使用

2026-12-29 UTC。在 GitHub 按 Stars 降序查 `anki in:name`、`flashcards csv in:readme language:HTML`、`flashcards in:name language:HTML`。分别查看前三、前十五和前十五条，从成熟学习工具、Web 题库和单文件候选各挑一项。只比较本次交付的适用性，未穷尽所有卡片软件。

| 候选与创建年份 | Stars | Forks | 截至核对日的维护、问题与适用性 |
|---|---:|---:|---|
| [Anki](https://github.com/ankitects/anki) · 2012 | 33,794 | 3,540 | 未归档。12 月有 [26.11 发布](https://github.com/ankitects/anki/releases/tag/26.11)及[端到端测试改动](https://github.com/ankitects/anki/pull/6076)。适合作长期学习对照。本次不让学生安装客户端，未部署。 |
| [Computer Science Flash Cards](https://github.com/jwasham/computer-science-flash-cards/blob/360cfdece0cdc89dd0446e72002912c721182a0a/README.md) · 2016 | 9,245 | 2,109 | 未归档。主分支最近可见合并是 2024 年的[依赖更新](https://github.com/jwasham/computer-science-flash-cards/pull/108)。提供自测，但需要 Python、Flask 和 SQLite，不符合双击单文件的边界。 |
| [FlashLearn](https://github.com/adCBueno/flashcards/blob/6a4f234671b49bda9269018ee13fed67df34b010/README.md) · 2026 | 21 | 0 | 未归档。5 月提交了实现和说明，未见正式发行，公开问题及合并请求查询为空。说明写着可直接打开 `index.html`，支持翻面和自评，值得实测。 |

FlashLearn 在本次 HTML 名称检索中排第三。它比前两项年轻，用户群和体量不同。低热度无法证明离线可靠，必须另查[实际依赖](https://github.com/adCBueno/flashcards/blob/6a4f234671b49bda9269018ee13fed67df34b010/index.html#L7-L10)，并在干净的浏览器中断网试跑。
选择只试跑 FlashLearn 的首次断网入口。README 有 MIT 声明，但未见单列的许可文件。只对照操作行为，不复制、分发任何候选源码、题库或依赖。无论文基线，也不把候选用作产品依赖。
