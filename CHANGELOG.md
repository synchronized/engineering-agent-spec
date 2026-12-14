# Changelog

## v1.0.0-rc.10

- 按交付阶段与实际影响选择验证范围，复用有效证据并避免重复触发 CI。发布验收仍需核对冻结提交。
- 修复 `diff` 读取未定义参数导致预览失败的问题，补充[已有项目首次接入步骤](docs/source-based-migration.md)。
- 固定 Bundle 中各文件的时间与平台标记。同一提交、相同输入字节和压缩环境下重复打包可得到相同 SHA-256。

## v1.0.0-rc.9

- 修复 Agent Core 和共享 Skills 中残留的项目占位表达。
- 项目与共享源码扫描报告明确区分 clean、dirty、unknown Git 工作区状态。
- 补充 Project Workflow 和 Skill Adapter 内容漂移检测测试；Profile 内容哈希检测沿用 rc.8 已有实现。


## v1.0.0-rc.8

- 修复 checkout 绝对路径包含 `build` 时错误过滤共享 Skills 和项目 scripts 的扫描缺陷。
- 增加共享源码 Skill 扫描和项目脚本清单的路径回归测试。


## v1.0.0-rc.7

- `analyze` 直接扫描项目工作树，不依赖发行包。
- `migrate` 新增 `--source`，直接读取共享规范仓库源码生成迁移草案，不要求先生成 Bundle。
- 迁移报告增加共享源码 Release、Commit、工作区状态、Core 哈希和 Skill 清单。
- 增加项目 Skill 与共享 Skill 的名称匹配候选报告；明确名称匹配不代表语义等价。
- Bundle 仍用于正式安装、升级和版本锁定。
- 补充源码模式与 Bundle 模式的职责说明及迁移测试。

## v1.0.0-rc.6

- 增加项目扫描与迁移草案生成的基础模块，为后续 CLI 接入准备只读清单和草案输出逻辑。
- 明确迁移输出必须位于项目目录之外，不覆盖原有 AGENTS.md、Skill 和专业指南。
- 该版本尚未提供可通过 `agent_spec.py` 调用的 `analyze` / `migrate` 子命令；命令行入口在 rc.7 补齐。

## v1.0.0-rc.5

- 新增 Python 标准库同步 CLI。
- 新增项目初始化、打包、检查、差异预览、更新、AGENTS 预览和安装验证命令。
- 增加 ZIP 路径与大小校验、发行包内部哈希校验、项目输入哈希和锁文件。
- 增加托管文件漂移检测、项目自有 Skill 保留、事务回滚和项目级互斥锁。
- 增加同步工具自动化测试。
