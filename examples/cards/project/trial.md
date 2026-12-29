# 断网打开后，学生能不能看第一题

对象为 [adCBueno/flashcards 固定提交](https://github.com/adCBueno/flashcards/tree/6a4f234671b49bda9269018ee13fed67df34b010)。2026-12-29 UTC，Windows 11，Playwright 1.66.1。仅在独立目录检出，未改动源码。
在仓库根执行 `node examples/cards/probe.cjs <固定检出目录>/index.html`。每个浏览器使用全新上下文，离线、无先前缓存，拒绝所有外部请求。通过 file URL 打开，等待 load 完成，再核对应用根节点、可见正文和按钮。

| 浏览器 | HTML 声明的外部脚本 | 路由层记录请求 | 根节点的子元素 | 正文字符 | 按钮 |
|---|---:|---:|---:|---:|---:|
| Chrome 159.0.8154.113 | 4 | 4 | 0 | 0 | 0 |
| Firefox 162.0.1 | 4 | 0 | 0 | 0 | 0 |
| WebKit 27.2 | 4 | 4 | 0 | 0 | 0 |

实际执行 3 组。浏览器都有标题，三次均未挂载界面。Chrome 与 WebKit 的四次外部请求指向 unpkg.com 和 cdn.tailwindcss.com。Firefox 未向本测试的拦截回调报告请求，不能据此推断它已拿到脚本。
[第 7–10 行](https://github.com/adCBueno/flashcards/blob/6a4f234671b49bda9269018ee13fed67df34b010/index.html#L7-L10)包含 React、ReactDOM、Babel 与 Tailwind 的外链。[页面入口](https://github.com/adCBueno/flashcards/blob/6a4f234671b49bda9269018ee13fed67df34b010/index.html#L34-L37)需要 Babel 处理并依赖 React。首次断网无法取得这些资源，未逐一隔离哪个脚本单独足以导致失败。
本次结论为启动失败，未复现，功能未验证。导入、翻面、自评、重练全部没走到。没有测试在线、带缓存或修改后的候选，不对这些场景下结论。
可选做法包括评估本地打包的许可与维护成本，或自己实现课堂所需的最少交互。案例采用后者。
