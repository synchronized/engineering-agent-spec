# Engineering Agent Specification

- 版本：v1.0.0-rc.12
- 状态：源码迁移模式候选版（Release Candidate）
- 许可证：MIT
- 仓库：`synchronized/engineering-agent-spec`

## 本版本内容

1. 通用 Agent Core 和 12 个共享 Skills。
2. Project Profile、Project Workflow 和 Adapter 机制。
3. Python CLI：`tools/agent_spec.py`。
4. 直接扫描项目和共享仓库源码的 `analyze`、`migrate` 命令。
5. Bundle 打包、检查、差异预览、更新和验证命令。
6. 自动化测试：`tests/`。

## 审查测试质量

使用 [test-quality-review](skills/test-quality-review/SKILL.md) 审查测试有效性与工程效率（Test Effectiveness & Efficiency），同时检查确定性、可靠性与可维护性。
评审变更时可只检查受影响的测试，评估整体测试体系时可做深度审查。

定期执行时，将[周期任务模板](skills/test-quality-review/references/periodic-task.md)交给项目调度器，
指定目标仓库、时间、可用证据与预算。默认只读并返回报告。共享仓库从 `skills/` 读取，安装后的项目从 `.agents/skills/` 读取。
安装或升级不会自动启用定时任务。

## 常用命令

```sh
# 运行测试
python -m unittest discover -s tests -v

# 直接扫描项目，不修改项目，也不需要 Bundle
python tools/agent_spec.py analyze \
  --project ../caors-core \
  --format json \
  --output ../caors-analysis.json

# 直接读取共享仓库源码，生成迁移草案，不需要 Bundle
python tools/agent_spec.py migrate \
  --project ../caors-core \
  --source . \
  --project-id caors \
  --output ../caors-migration-draft

# 从共享仓库源码生成正式发行 Bundle
python tools/agent_spec.py package

# 初始化一个全新项目的适配目录（先预览）
python tools/agent_spec.py init --project ../my-project
python tools/agent_spec.py init --project ../my-project --apply

# 使用固定 Bundle 安装或升级（先预览）
python tools/agent_spec.py update \
  --project ../my-project \
  --bundle dist/engineering-agent-spec-v1.0.0-rc.12.zip \
  --sha256 <trusted-sha256>

# 明确授权后执行写入
python tools/agent_spec.py update \
  --project ../my-project \
  --bundle dist/engineering-agent-spec-v1.0.0-rc.12.zip \
  --sha256 <trusted-sha256> \
  --apply

python tools/agent_spec.py check --project ../my-project
python tools/agent_spec.py verify --project ../my-project
```

## Development Mode 与 Release Mode

- **Development Mode**：`analyze` 和 `migrate` 直接读取本地项目与共享仓库工作树，适合开发、调查和迁移草案生成。允许读取尚未提交的源码修改，并在报告中记录 Git commit 与工作区状态。
- **Release Mode**：`package` 生成固定版本 Bundle；`diff`、`update` 使用 Bundle 完成可复现的安装和升级。正式写入要求可信 SHA-256 和 `--apply`。

迁移草案必须输出到项目目录之外的空目录，不会覆盖或删除原项目文件。Skill 名称匹配仅是候选分类，不代表内容或职责等价。

## rc.8 修正

- 修复共享仓库或项目位于名为 `build` 的上级目录时，扫描器错误过滤 Skill 和 scripts 文件的问题。
- 排除目录规则只检查扫描根目录下的相对路径，不检查绝对路径祖先。
- 增加对应回归测试。

## rc.9 修正

- 修复 Agent Core 和共享 Skills 中残留的“适合 当前项目”占位表达，统一为自然的通用表述。
- 项目与共享源码扫描报告将 Git 工作区状态明确区分为 clean、dirty、unknown，不再把无法读取 Git 状态误报为干净。
- 确认并加强 Project Manifest、Profile、Workflow 和 Adapter 输入内容的漂移回归测试；Profile 内容哈希检测已在 rc.8 实现，本版补充 Workflow 与 Adapter 覆盖。

## rc.10 更新

- 按交付阶段与实际影响选择验证范围，复用有效证据并避免重复触发 CI。发布验收仍需核对冻结提交。
- 修复 `diff` 读取未定义参数导致预览失败的问题，补充[已有项目首次接入步骤](docs/source-based-migration.md)。
- 固定 Bundle 中各文件的时间与平台标记。同一提交、相同输入字节和压缩环境下重复打包可得到相同 SHA-256。

## rc.11 更新

- `dev-flow` 明确两种发布流程的适用条件。项目允许且分支保护支持时，可在候选提交验收通过后快进合并。需要新合并提交时，对最终提交执行发布验收。
- `delivery-verification` 核对 CI 实测提交、标签、制品清单和下载摘要。复用通过验收的同一批制品，字节变化时重新验收。
- 迁移工具新增对 `docs/engineering/` 下工程文档入口的识别，保留 `docs/guides/` 兼容性。同步更新仓库内的 CAORS 适配示例。

升级 Bundle 只更新共享规范。项目的 Actions 触发条件、合并策略和发布脚本需在对应项目中配置。

## 当前限制

- `analyze` 和 `migrate` 不从 GitHub 自动下载源码；调用者需要提供本地工作树路径。
- SHA-256 用于完整性校验，不是数字签名；摘要必须通过可信渠道取得。
- 项目扫描只提供文件和结构线索，不判断架构事实是否有效。
- Profile、Workflow 和 Adapter 必须由 Agent 阅读源码和项目指南后补全，并经用户确认重要决策。
- 迁移草案不会覆盖、移动或删除旧 AGENTS.md、Skill 和专业指南。
- 正式安装使用固定 Bundle；不建议将可变 `main` 工作树直接用于正式项目升级。
- Cursor / Codex 客户端发现和调用尚未完成端到端验收。
