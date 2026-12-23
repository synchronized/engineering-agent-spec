# 文档与 Skill 导航

首次接入、升级及冲突处理见[项目入口](../README.md#接入前准备)。已有手写规范先看[源码迁移](source-based-migration.md)。查看[模板](../templates/project/.agent-spec/manifest.json)和[适配示例](../examples/caors/README.md)了解项目输入。当前参数以对应版本的 `python tools/agent_spec.py --help` 和子命令帮助为准。

## 按任务选 Skill

| 需要解决的问题 | 入口 |
|---|---|
| 需求不明确或前提需要澄清 | [问题重构](../skills/problem-framing/SKILL.md) |
| 查明技术事实或外部约束 | [技术调查](../skills/technical-investigation/SKILL.md) |
| 追踪调用链与运行机制 | [源码调查](../skills/source-investigation/SKILL.md) |
| 划分模块、设计接口与契约 | [架构设计](../skills/architecture-design/SKILL.md) |
| 比较方案和代价 | [设计评估](../skills/design-evaluation/SKILL.md) |
| 用实验验证假设 | [实验验证](../skills/experimental-validation/SKILL.md) |
| 实施修复、功能或重构 | [工程任务](../skills/engineering-task/SKILL.md) |
| 检查工程变更的缺陷和风险 | [工程审查](../skills/engineering-review/SKILL.md) |
| 核查测试能否捕获缺陷及其成本 | [测试质量审查](../skills/test-quality-review/SKILL.md) |
| 追查构建依赖、重复工作和安装消费风险 | [构建系统审查](../skills/build-system-review/SKILL.md) |
| 随工程变更修订说明和索引 | [文档维护](../skills/documentation-maintenance/SKILL.md) |
| 查证读者能否找到、理解并完成任务 | [文档质量审查](../skills/documentation-quality-review/SKILL.md) |
| 排查 Skill 误触发、指令冲突或多余操作 | [文档质量审查的 Skill 专项指南](../skills/documentation-quality-review/references/skill-effectiveness.md) |
| 对照目标和证据验收交付 | [交付验收](../skills/delivery-verification/SKILL.md) |
| 管理工作树、PR 和发布 | [开发流程](../skills/dev-flow/SKILL.md) |

## 审查记录与历史资料

- [Core 与 14 个 Skill 的有效性审查](skill-effectiveness-review-rc17.md)列出授权边界、重复规则和入口选择正反例。
- [分支指令审查](branch-instruction-review-rc17.md)记录 rc.16 到 rc.17 的触发边界、项目覆盖与复验场景。

- 首轮[测试质量审查](test-quality-review-2026-12-21.md)、[文档质量审查](documentation-quality-review-2026-12-21.md)与[构建系统审查](build-system-review-2026-12-21.md)仅描述各自的基线和样本。
- 历史设计包括 rc.3 的[架构](architecture-v1.0.0-rc.3.md)、[同步契约](synchronization-v1.0.0-rc.3.md)和[验收计划](acceptance-v1.0.0-rc.3.md)，以及 [rc.4 迁移](migration-v1.0.0-rc.4.md)、[rc.5 同步工具](synchronization-tool.md)与 [rc.6 验证工具](migration-and-validation-v1.0.0-rc.6.md)。其中的参数和命令只适用于相应阶段。
- 缺陷背景见 [rc.8 路径过滤](scan-path-filtering-fix-v1.0.0-rc.8.md)和 [rc.9 迁移状态](rc9-generic-core-and-migration-status.md)。版本变化见[变更记录](../CHANGELOG.md)。
