<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 CAORS contributors -->

## CAORS 开发流程

下列路径相对于 CAORS 仓库根目录。推送、创建 PR、合并与公开发布均按用户授权范围执行。工作树位置、日常分支约定见 开发指南（`docs/engineering/development.md`）。

- **核对版本计划**：处理版本开发时，在承接实现的分支上核对关联 Issue、PR 和验收入口。按开发指南（`docs/engineering/development.md#开发到发布`）交接范围与依赖，临时步骤留在本地。
- **跟进需求变化**：复用功能分支和已有 PR，将已确认的变更、理由和验收条件写回关联 Issue 或 PR。遇到插单或实验，先判断是否需要继承当前提交，再按单人功能开发（`docs/engineering/development.md#单人功能开发`）选择分支起点与工作树。
- **选择目标分支**：判断其他版本任务延期时，这项改动单独进入 `main` 能否保持调用方正常工作。能独立交付就向 `main` 提 PR。确需跨模块同步切换时，子 PR 指向临时集成分支，汇总 PR 指向 `main`，写清能结束该分支的验收条件。
- **核对 PR 去向**：从仓库内运行 `python scripts/pr_flow.py --base main --integration <集成分支>`。报告按精确提交的祖先关系判断。遇到 squash、rebase 或后续回退，结合已合并 PR 与差异核实实际内容。用户询问批准情况时另查 GitHub 的 review decision 和评审记录。
- **收口重复 PR**：核对旧 PR 最新提交已进入汇总分支，并检查未处理的讨论。建议关闭时给出承接的汇总 PR；执行前按用户授权区分创建、关闭、合并和删除。查询请求只返回结论。
- **回收工作区**：用 `git worktree list` 区分检出目录与分支引用，核对未提交和未推送的工作。移除 detached 工作树前确认其提交可找回。实验分支按开发指南（`docs/engineering/development.md#工作树`）核对已采纳、已否决和待移植成果，保留独有内容的恢复入口，再按用户指定的本地或远端范围清理。

### 发布版本

按发布指南（`docs/engineering/release.md`）区分本次委托的阶段：

1. **准备候选**：明确版本号、源码或 SDK 交付范围、预发布标记及阻塞项。功能合入主线后，从最新 `origin/main` 创建 `release/X.Y.Z`，用同一 PR 收口版本元数据、CHANGELOG、范围和候选验收证据。
2. **验收**：冻结准备 PR 合入主线的完整 SHA。按发布清单（`docs/engineering/checklists/release-readiness.md`）核对该 SHA 的 CI、安装消费和实际交付字节，留存原始 manifest 与 SHA-256。缺陷修复走开发流程，换提交后重新验收。
3. **公开发布**：用户明确委托公开该版本时，核对标签可用、验收 SHA 和预发布标记，再创建标签并发布同一批附件。网络中断先查询远端状态；已公开内容有误时记录问题并发布修订版。
4. **下载复核**：在仓库目录运行 `python scripts/verify_release_download.py --manifest <发布前留存的manifest路径>`。成功后将实际 Release 链接与复核结果写回准备 PR。缺少原始验收材料时如实标明证据缺口。
