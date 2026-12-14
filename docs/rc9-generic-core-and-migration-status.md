# v1.0.0-rc.9：共享提示词与迁移报告修正

## 变更基线

- 共享仓库：`synchronized/engineering-agent-spec`
- 基线版本：v1.0.0-rc.8
- 目标版本：v1.0.0-rc.9

## 1. 通用文本修正

扫描 `core/AGENTS.md` 和 11 个共享 Skill，发现三处不自然的占位表达“适合 当前项目”，分别位于：

- `core/AGENTS.md`
- `skills/design-evaluation/SKILL.md`
- `skills/problem-framing/SKILL.md`

统一改为“适合本项目”，并增加回归测试扫描全部 Core/Skill 文件，防止该占位表达重新进入共享提示词。

## 2. Git 工作区状态报告

此前迁移报告使用“干净或不可用”描述空的 porcelain 输出，混淆了两种不同状态。

现在统一为：

- `clean`：Git status 命令成功，porcelain 输出为空。
- `dirty`：Git status 命令成功，porcelain 输出非空。
- `unknown`：无法执行 Git status 或无法取得状态。

项目扫描 JSON、共享源码清单和 Markdown 迁移报告都记录明确状态。Detached HEAD 不会因为 branch 名称为空而被错误标记为 unknown；工作区状态以 Git status 命令是否成功为准。

## 3. Project 输入漂移检测

检查 rc.8 现有实现后确认，`project_input_hashes()` 已对以下输入计算 SHA-256，并在 lock.json 的 `inputs` 字段中保存：

- `.agent-spec/manifest.json`
- `.agent-spec/project-profile.md`
- `.agent-spec/project-workflow.md`
- Manifest 声明的每个 Skill Adapter

`check` 和 `verify` 已比较当前输入哈希与 lock。rc.9 不重复实现该功能，而是补充 Workflow 与 Adapter 内容被修改但版本号未变化时的回归测试；保留原有 Profile 漂移测试。

## 4. 验证边界

本次新增自动化测试覆盖：

- clean / dirty / unknown 状态分类。
- 非 Git 项目不得被报告为 clean。
- 共享源码迁移报告显示 Git 状态。
- Workflow 内容漂移。
- Adapter 内容漂移。
- Core 和全部共享 Skill 的已知占位表达扫描。

本次 GitHub 文件更新尚未在本地运行 Python 测试。合并前应在仓库工作树执行：

```powershell
python -m unittest discover -s tests -v
```
