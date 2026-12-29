# 查哪些迁移经验值得信任

2026-12-29 UTC，在 GitHub 按 Stars 降序查询 `alembic in:name`、`sqlite-utils in:name`、`sqlite migration in:name,description language:Python`，每组查看前十五条。筛选能对已有 SQLite 表做演进或管理迁移的工具。未检索全部图书管理系统。

| 项目与创建年份 | Stars | Forks | 维护与适用判断 |
|---|---:|---:|---|
| [SQLAlchemy / Alembic](https://github.com/sqlalchemy/alembic) · 2018 | 4,518 | 406 | 未归档。[1.20.1 发布](https://github.com/sqlalchemy/alembic/releases/tag/rel_1_20_1)，12 月仍在[维护主分支](https://github.com/sqlalchemy/alembic/commit/4b654a2d2ac91bc4e9ac11e9341dc752b3e18dfa)。适合管理 SQLAlchemy 的迁移。本案例只用标准库，未引入该技术栈。 |
| [sqlite-utils](https://github.com/simonw/sqlite-utils) · 2018 | 2,295 | 333 | 未归档。12 月 14 日[发布 4.4](https://github.com/simonw/sqlite-utils/releases/tag/4.4)。[上游 #762](https://github.com/simonw/sqlite-utils/issues/762) 及 [4.2 变更记录](https://github.com/simonw/sqlite-utils/blob/4.4/docs/changelog.rst#L105-L124)直接涉及改名时的 CHECK 约束。 |
| [sqlite-migrate](https://github.com/simonw/sqlite-migrate) · 2023 | 89 | 4 | 已归档。2026 年 7 月[维护方合并退役说明](https://github.com/simonw/sqlite-migrate/pull/19)，推荐迁往 sqlite-utils。排除依据是退役与维护方向。 |

Alembic 的关注度更高。这里要验证原始 SQLite 表改名是否保留约束，sqlite-utils 的维护说明和[命令接口](https://github.com/simonw/sqlite-utils/blob/4.4/docs/cli.rst#L2278-L2308)与问题直接相符。选择 3.38 和 4.4 两个版本在两个独立环境做对照，不推断中间每个版本的行为。
两个工具版本只作外部试验，不随案例分发。生产方案不复用它们的代码或引入运行依赖。只比较工程行为，不提出论文复现结论。
