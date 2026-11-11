# ADR-005：业务数据进本地 PostgreSQL

## 状态
| 字段 | 值 |
|------|-----|
| 状态 | Accepted |
| 决策日期 | 2026-08-24 |
| 决策者 | Architect |
| 适用范围 | ox-steward 持久化 |

## 背景（Context）

日程、周期提醒、姿态、头顶消息原先写在 `data/*.json`。开发态与安装态目录不同，换启动方式或重装后看起来像数据丢了。

## 决策（Decision）

选本地 PostgreSQL（本机已有 17）。表 `ox_store(key, payload jsonb)`。`DATABASE_URL` 有值则走 PG；`OX_STORE=json` 留给 verify / pytest。首次启动把现有 json 迁进空 key。记事仍写 Obsidian。

## 后果（Consequences）

- 更新 `.app` 不再丢日程 / 姿态
- 打包需带上 `psycopg`
- PG 不可用时回退 json，并打错误日志
