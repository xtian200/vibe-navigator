# 首轮检查 · 自测卡

2026-12-29 UTC，Windows 11，Chrome 159.0.8154.113，桌面 1440 × 900，Playwright 1.66.1 与 axe-core 4.14.1。
在仓库根目录运行 `node tools/browser.cjs cards`。最早版本的 cards.html 文件 SHA-256 是 1860f7a599741c7430461dc9a3ce482c19b0984b4b4883bd9cc5b85f73479983。
操作是从样题按两次 Tab，再按 Enter。实际执行到第一题，答案未显示，焦点在“查看答案”。此时 axe 报告 page-has-heading-one，等级 moderate。
输入视图唯一的 h1 已隐藏，答题和总结视图原来只有 h2。脚本以退出码 1 停在答题视图，未继续测总结。当轮未覆盖的设备与行为均不判通过。
保留题库和状态逻辑，调整当前标题层级。下一轮同时核对开始、答题、总结和输入纠错。
