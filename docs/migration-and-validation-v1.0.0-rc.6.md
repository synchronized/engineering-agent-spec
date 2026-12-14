# 项目迁移与规范验证工具 v1.0.0-rc.6

## 新增命令

### analyze

只读扫描现有项目，识别：
- 根 Agent 指令入口。
- `.agents/skills`、`.cursor/skills`、`.codex/skills` 下的 Skill。
- 文档入口、构建文件、CI workflow 和 scripts。
- Git 分支、commit 和工作区状态。

示例：

```sh
python tools/agent_spec.py analyze --project ../caors-core
python tools/agent_spec.py analyze --project ../caors-core --format json --output /tmp/caors-inventory.json
```

扫描结果是迁移线索，不是项目架构事实。

### migrate

根据分析结果生成外部迁移草案目录，不修改目标项目：

```sh
python tools/agent_spec.py migrate \
  --project ../caors-core \
  --output ../caors-agent-migration-draft \
  --bundle dist/engineering-agent-spec-v1.0.0-rc.6.zip \
  --sha256 <trusted-sha256>
```

生成：
- `.agent-spec/manifest.json`
- `.agent-spec/project-profile.md`
- `.agent-spec/project-workflow.md`
- `legacy-inventory.json`
- `migration-report.md`

迁移草案不会自动覆盖或移动旧 AGENTS.md、Skill 或专业指南。Agent 应审查清单并核实项目事实，再由用户确认迁移结果。

### report

从 `legacy-inventory.json` 重新生成 Markdown 报告：

```sh
python tools/agent_spec.py report --input ../caors-agent-migration-draft/legacy-inventory.json
```

### validate

使用 `jsonschema` 对 Project Manifest、Agent Spec Lock 和 Release Manifest 执行 JSON Schema Draft 2020-12 验证：

```sh
python -m pip install -r requirements-dev.txt
python tools/agent_spec.py validate --project ../caors-core
python tools/agent_spec.py validate --bundle dist/engineering-agent-spec-v1.0.0-rc.6.zip --sha256 <trusted-sha256>
```

### test-project / test-skills

- `test-project` 检查项目 Manifest、Adapter 以及 Profile/Workflow 中的本地链接。
- `test-skills` 检查发行包 Skill 名称、description、references，并可用 `--require-core-set` 检查当前 11 个共享 Skill 集合。

这些检查不等同于 Cursor 或 Codex 客户端实测。

## 安全边界

- `analyze` 是只读操作。
- `migrate` 只写入用户指定的外部输出目录，并拒绝覆盖非空目录。
- 迁移报告不自动判定规则有效性、架构归属或 Skill 语义。
- 旧 AGENTS.md 和项目专属 Skill 保留原位，直到用户审查并明确完成迁移。
- Profile 和 Workflow 草案中的 TODO 必须由 Agent 根据源码和专业指南核实。
