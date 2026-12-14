# 基于源码的项目迁移

`analyze` 和 `migrate` 面向开发与迁移阶段，直接读取共享仓库工作树，不要求先运行 `package`。

```sh
python tools/agent_spec.py analyze --project ../caors-core --format json --output ../caors-analysis.json
python tools/agent_spec.py migrate --project ../caors-core --source . --project-id caors --output ../caors-migration-draft
```

`--source` 必须指向包含 `VERSION`、`core/AGENTS.md` 和 `skills/` 的共享规范仓库根目录。迁移草案输出目录必须位于被扫描项目之外，且目标目录必须不存在或为空。

迁移过程只读项目和共享源码，并在外部输出目录生成：

- `.agent-spec/manifest.json`
- `.agent-spec/project-profile.md`
- `.agent-spec/project-workflow.md`
- `legacy-inventory.json`
- `migration-report.md`
- `shared-source-inventory.json`

Skill 名称匹配仅是候选分类，不代表内容等价。迁移工具不会自动把旧 Skill 改写成共享 Skill 或 Adapter，也不会修改项目文件。

正式安装和升级继续使用 `package` 生成的版本化 Bundle。
