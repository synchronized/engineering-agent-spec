# 基于源码的项目迁移

`analyze` 和 `migrate` 面向开发与迁移阶段，直接读取共享仓库工作树，不要求先运行 `package`。

```sh
python tools/agent_spec.py analyze --project ../my-project --format json --output ../analysis.json
python tools/agent_spec.py migrate --project ../my-project --source . --project-id my-project --output ../migration-draft
```

从共享规范仓库根目录运行，按实际情况替换项目路径与标识。分析报告须放在目标项目之外，文件不能已存在。
`--source` 必须指向包含 `VERSION`、`core/AGENTS.md` 和 `skills/` 的共享规范仓库根目录。草案目录必须同时位于被扫描项目和共享源码目录之外，且不存在或为空。重试时选择新的输出路径，保留旧报告。

迁移过程只读项目和共享源码，并在外部输出目录生成：

- `.agent-spec/manifest.json`
- `.agent-spec/project-profile.md`
- `.agent-spec/project-workflow.md`
- `legacy-inventory.json`
- `migration-report.md`
- `shared-source-inventory.json`

Skill 名称匹配仅是候选分类，不代表内容等价。迁移工具不会自动把旧 Skill 改写成共享 Skill 或 Adapter，也不会修改项目文件。

正式安装和升级继续使用 `package` 生成的版本化 Bundle。

## 首次接管已有规范

1. 从干净的任务分支或独立工作树开始，确保旧指令和 Skill 可从 Git 或外部备份恢复。
2. 核对草案与项目源码、指南和旧规则。补全 Profile 和 Workflow，按职责把项目差异写入
   `.agent-spec/adapters/<skill>/project-adaptation.md`，在 manifest 的 adapters 中声明对应共享 Skill。
3. 将审查后的适配输入放入项目。首次安装会拒绝覆盖未托管的同路径文件。逐项确认职责已承接后，
   将冲突文件移出生成路径并更新旧链接，保留仍有独立职责的项目 Skill。
4. 对同一份固定 Bundle 和可信 SHA-256 先执行 `diff`，审查增删清单。获授权后执行
   `update --apply`，再运行 `check`、`verify` 和第二次 `diff`。命令参数见 [安装或升级](../README.md#安装或升级)。
5. 检查 Git 差异，确认旧规则、项目链接和客户端发现情况。将适配输入、生成文件与锁文件一起提交。
   如安装中断，先检查工作树和事务状态，恢复未被接管的旧指令，避免留下缺失的项目入口。
