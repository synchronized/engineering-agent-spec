# CAORS 项目适配示例

[项目输入](.agent-spec/manifest.json)与 [caors-core 对应提交](https://github.com/synchronized/caors-core/tree/c52826a637d13cce43b13a6e99dd920cec050930/.agent-spec) 一致。示例只包含生成所需的项目输入。锁文件和托管文件由工具在目标项目生成。适配器中的相对路径以 CAORS 项目根目录为准。

CAORS 将日常计划留在本地，协作任务写入 Issue 或 PR，发布验收证据随准备 PR、Release 和制品清单保存。其他项目可独立选择自己的文档布局。

## 核对项目规则

此快照的[项目工作流](.agent-spec/project-workflow.md#推荐工作流)要求独立任务从最新 `origin/main` 创建短期分支，优先于共享的分支复用默认值。升级共享包会保留这项项目输入。其他项目如需沿用共享默认值，接入时可仅保留本项目的分支命名、隔离条件与工作树位置。实际项目现行约定请查对应版本。

- [文档职责](https://github.com/synchronized/caors-core/blob/c52826a637d13cce43b13a6e99dd920cec050930/DOCUMENTATION_GUIDE.md)
- [开发流程](https://github.com/synchronized/caors-core/blob/c52826a637d13cce43b13a6e99dd920cec050930/docs/engineering/development.md)
- [验证策略](https://github.com/synchronized/caors-core/blob/c52826a637d13cce43b13a6e99dd920cec050930/docs/engineering/ci.md)
- [发布流程](https://github.com/synchronized/caors-core/blob/c52826a637d13cce43b13a6e99dd920cec050930/docs/engineering/release.md)
