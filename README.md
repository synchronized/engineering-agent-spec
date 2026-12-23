# Engineering Agent Specification

- 版本：v1.0.0-rc.17
- 状态：源码迁移模式候选版（Release Candidate）
- 许可证：MIT
- 仓库：`synchronized/engineering-agent-spec`

## 本版本内容

1. 通用 Agent Core 和 14 个共享 Skills。
2. Project Profile、Project Workflow 和 Adapter 机制。
3. Python CLI：`tools/agent_spec.py`。
4. 直接扫描项目和共享仓库源码的 `analyze`、`migrate` 命令。
5. Bundle 打包、检查、差异预览、更新和验证命令。
6. 自动化测试：`tests/`。

## 开发分支与交付

默认复用当前可用的开发分支。若当前在主线，首次修改前创建开发分支。多个功能按逻辑分别提交，准备交付时可以直接从该分支提一个 PR。用户或项目另有约定时按其执行。

切换任务主题无需另开分支或拆分 PR。需要并行隔离、独立评审或独立交付时再分支处理。多个相关分支可按 [dev-flow 的批次集成指南](skills/dev-flow/references/batch-integration.md) 在本地集成、验证后统一提审。

集中提审可以减少逐分支开 PR 触发的检查。升级规范不会改变项目的自动触发规则，推送、更新 PR 和合入主线仍可能分别触发 CI。

## 审查构建系统

手动使用 [build-system-review](skills/build-system-review/SKILL.md) 审查构建图、依赖、缓存、安装消费与 CI 成本。
例如「对照干净构建、无改动重跑和单项变更，核实哪些输出被重写，检查增量结果是否与同输入的干净构建一致」。
支持增量、专项和深度审查。默认只读，项目特定命令、支持矩阵与运行预算可写入项目的
`.agent-spec/adapters/build-system-review/project-adaptation.md`，并在 manifest 的 adapters 中声明该 Skill。

## 选择文档任务

- 日常更新、拆分或迁移文档，使用 [documentation-maintenance](skills/documentation-maintenance/SKILL.md)。
- 排查用户为何无法按文档完成任务，使用 [documentation-quality-review](skills/documentation-quality-review/SKILL.md)。例如「从首次接入者的角度审查安装指南，核对参数、默认值和配置保护，在临时项目复验并报告首次阻塞点」。
- 排查 Skill 误触发、指令冲突或多余操作时，手动使用文档质量审查的 [Skill 描述与指令有效性审查](skills/documentation-quality-review/references/skill-effectiveness.md)。例如「比较主线和开发分支上的同一修改请求，找出哪些规则会导致多建分支」。
- 查看[全部 Skill 的选择建议和文档索引](docs/README.md)。文档审查按需手动执行，默认只报告发现。

## 审查测试质量

使用 [test-quality-review](skills/test-quality-review/SKILL.md) 审查测试有效性与工程效率（Test Effectiveness & Efficiency），同时检查确定性、可靠性与可维护性。
评审变更时可只检查受影响的测试，评估整体测试体系时可做深度审查。

定期执行时，将[周期任务模板](skills/test-quality-review/references/periodic-task.md)交给项目调度器，
指定目标仓库、时间、可用证据与预算。默认只读并返回报告。共享仓库从 `skills/` 读取，安装后的项目从 `.agents/skills/` 读取。
安装或升级不会自动启用定时任务。

## 接入前准备

从共享规范源码根目录运行，先准备已有目标目录。示例使用 Python 3.13 和 POSIX shell，路径按实际情况替换。
发布附件中的 Bundle 包含 Core、Skills 和清单，运行 CLI 还需对应版本的源码。当前开发版发布状态见 [CHANGELOG](CHANGELOG.md)。

选择符合现状的一条路径，再进入安装或升级。

- **已有手写规范**。先按[迁移指南](docs/source-based-migration.md)扫描并在外部生成草案，补全项目输入，保留旧文件备份。不要运行 init。
- **已经安装**。保留现有适配输入和锁文件，直接预览升级。
- **全新项目**。先预览，在确认目标和写入范围后创建骨架。

```sh
python tools/agent_spec.py init --project ../my-project
python tools/agent_spec.py init --project ../my-project --apply
```

创建骨架后，在目标项目的 `.agent-spec/manifest.json` 中将 `replace-me` 改为项目标识，例如 `my-project`。
使用小写字母、数字和连字符，以字母或数字开头。填写同目录的 `project-profile.md` 和 `project-workflow.md`，删除模板提示。
可参考[项目适配示例](examples/caors/README.md)。安装检查无法判断占位文字或项目事实是否正确。

## 安装或升级

以下示例假设固定 ZIP 位于 `dist/`。先将 `BUNDLE` 设置为实际路径，将 `SHA256` 设置为可信渠道核对过的完整摘要。示例文件名对应本源码版本。

```sh
BUNDLE=dist/engineering-agent-spec-v1.0.0-rc.17.zip
python tools/agent_spec.py diff --project ../my-project --bundle "$BUNDLE" --sha256 "${SHA256:?请先设置可信摘要}"
```

审查项目标识、增删、更新与锁文件变化。未托管文件冲突按[首次接管步骤](docs/source-based-migration.md#首次接管已有规范)处理。
托管文件发生漂移时先备份差异，将需保留的定制移入项目适配。确认内容已承接后，从可信备份恢复与原锁文件一致的托管文件，再重新预览。无法确认时停止写入，保留原文件和锁。
确认写入授权后在同一终端逐条执行，任一步失败先停止处理。

```sh
python tools/agent_spec.py update --project ../my-project --bundle "$BUNDLE" --sha256 "$SHA256" --apply
python tools/agent_spec.py check --project ../my-project
python tools/agent_spec.py verify --project ../my-project
python tools/agent_spec.py diff --project ../my-project --bundle "$BUNDLE" --sha256 "$SHA256"
```

预期最后一次预览无文件或锁文件变化。另核实根 `AGENTS.md` 中的项目标识和规则、`.agents/skills/` 中的适配文件及客户端发现情况。
rc.13 的 CLI 仍会校验全部托管文件，仅写入新增或内容变化的托管文件。没有文件或锁数据变化时跳过更新事务，进程互斥锁仍正常使用。使用旧版 CLI 安装新 Bundle 不会更新 CLI 自身。

## 开发与打包

在共享仓库运行测试并生成本地 ZIP 和摘要文件。打包前检查 `dist/`，同版本默认输出会被替换。需要保留旧包时用 `--output` 指定新路径。

```sh
python -m unittest discover -s tests -v
python tools/agent_spec.py package
```

## Development Mode 与 Release Mode

- **Development Mode**：`analyze` 和 `migrate` 直接读取本地项目与共享仓库工作树，适合开发、调查和迁移草案生成。允许读取尚未提交的源码修改，并在报告中记录 Git commit 与工作区状态。
- **Release Mode**：`package` 生成固定版本 Bundle；`diff`、`update` 使用 Bundle 完成可复现的安装和升级。正式写入要求可信 SHA-256 和 `--apply`。

迁移草案必须输出到项目目录之外的空目录，不会覆盖或删除原项目文件。Skill 名称匹配仅是候选分类，不代表内容或职责等价。

升级 Bundle 只更新共享规范。项目的 Actions 触发条件、合并策略和发布脚本需在对应项目中配置。

## 当前限制

- `analyze` 和 `migrate` 不从 GitHub 自动下载源码；调用者需要提供本地工作树路径。
- SHA-256 用于完整性校验，不是数字签名；摘要必须通过可信渠道取得。
- 项目扫描只提供文件和结构线索，不判断架构事实是否有效。
- Profile、Workflow 和 Adapter 必须由 Agent 阅读源码和项目指南后补全，并经用户确认重要决策。
- 迁移草案不会覆盖、移动或删除旧 AGENTS.md、Skill 和专业指南。
- 正式安装使用固定 Bundle；不建议将可变 `main` 工作树直接用于正式项目升级。
- Cursor / Codex 客户端发现和调用尚未完成端到端验收。
