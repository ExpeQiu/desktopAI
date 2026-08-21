# ADR-003：Mac DMG 本地安装包

## 状态
| 字段 | 值 |
|------|-----|
| 状态 | Accepted |
| 决策日期 | 2026-08-20 |
| 决策者 | Architect |
| 适用范围 | ox-steward 发布 |

## 背景（Context）

开发态靠 `scripts/start.sh` 起 venv + Electron。要变成可拖进「应用程序」的本机软件，必须把 FastAPI 与悬浮层打进同一个 `.app`。

## 选项（Options Considered）

| # | 选项 | 优势 | 劣势 |
|---|------|------|------|
| A | PyInstaller 冻结后端 + electron-builder 组 .app + hdiutil 打 DMG | 用户机不需要 Python；双击即用 | 包体积大；需单独打包脚本 |
| B | 把源码和 venv 塞进 .app | 实现快 | venv 不可移植；依赖用户 Python |
| C | 只发 Electron，运行时 pip 安装 | 包小 | 首次启动慢且易失败 |

## 决策（Decision）

选 **A**。`./scripts/package-dmg.sh` 产出 `dist/OxSteward-0.1.0-arm64.dmg`。

- 只读资源（场景、Skill、形象）在 `Contents/Resources/bundle`
- 可写数据与 `.env` 在 `~/Library/Application Support/ox-steward`
- 未做 Apple 公证；本机用 ad-hoc 签名。若系统拦截：右键 → 打开

## 后果（Consequences）

- 换密钥仍改用户目录 `.env` 后重启应用
- 重新打包即可刷新 `.app` / DMG，不改场景合同结构
