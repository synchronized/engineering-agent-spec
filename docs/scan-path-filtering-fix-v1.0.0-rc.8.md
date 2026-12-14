# 扫描路径过滤缺陷修复 v1.0.0-rc.8

## 现象

在 Windows PowerShell 中从以下目录运行迁移命令：

`D:\\sunday\\workspace\\build\\github\\synchronized\\gneiss\\engineering-agent-spec`

并传入 `--source .`，工具报错：

`共享源码 skills/ 下没有 SKILL.md`

项目扫描结果也未列出根目录下实际存在的 `scripts/` 文件。

## 根因

`tools/project_migration.py` 的 `analyze_shared_source()` 和 `analyze_project()` 在排除目录时，对 `Path.parts` 检查 `EXCLUDED_DIRS`。

`Path.parts` 包含完整绝对路径的所有祖先目录。用户的仓库路径中存在祖先目录 `build`，而 `EXCLUDED_DIRS` 正好包含 `build`。因此：

- 每个 `skills/<name>/SKILL.md` 的绝对路径都包含 `build`，被错误跳过。
- `scripts/` 中每个文件的绝对路径也包含 `build`，被错误跳过。

这不是 `--source .` 的路径写法问题，也不是共享仓库缺少 Skills。

## 修复

排除目录规则改为检查相对于扫描根目录的路径：

- Skill 扫描：相对于 `skills_root`。
- 项目脚本扫描：相对于 `scripts_root`。

绝对路径中的 `build`、`vendor` 等祖先目录不再影响扫描结果；被扫描子树内部的生成目录仍然会被排除。

## 回归测试

新增两个测试：

1. 共享仓库放在 `build/workspace/engineering-agent-spec` 时仍能发现 Skill。
2. 项目放在 `build/workspace/sample-project` 时仍能发现 `scripts/check.py`。

## 迁移分析结果注意事项

在修复前生成的分析报告可能存在 scripts 清单假阴性。应使用 rc.8 重新运行 `analyze`，不能把旧报告中的空脚本列表当作项目没有脚本。
