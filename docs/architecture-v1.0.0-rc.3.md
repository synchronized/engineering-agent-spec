# 共享规范架构 v1.0.0-rc.3

## 已确认决策
仓库 synchronized/engineering-agent-spec，MIT，完全生成 AGENTS.md，弱工作流，平衡自主权，重大架构和产品决策由用户确认。按 CAORS、Granit、Gneiss 顺序接入。

## 目录与所有权
共享仓库根 AGENTS.md 管理自身开发；core/AGENTS.md 是分发源。skills/<name>/SKILL.md 包含四个 Workflow、六个 Capability 和 dev-flow。templates/project/.agent-spec 提供项目模板；schemas 提供三个 JSON 契约；tools/agent_spec.py 是唯一 CLI 入口；tests 保存自动化夹具；docs 保存设计和发布说明。VERSION 是共享发行版本唯一来源。
项目根 AGENTS.md、共享 Skill 文件及安装后的 adapter 副本由工具管理。项目维护 .agent-spec/manifest.json、project-profile.md、project-workflow.md、adapters/ 和原有专业指南。lock.json 由工具维护。项目其他 Skill 不属于工具管理范围。

## 生成契约
固定顺序拼接 Core、Profile、Workflow，统一 UTF-8 LF，固定标题和生成声明，不含时间戳。源文件使用二级标题，路径按最终根目录解释。完全生成，不设自由编辑区域。项目 Profile 仅包含稳定定位、关键约束和文档入口；Workflow 仅包含必须常驻的操作边界及指南入口。具体命令仍由项目指南维护。
Adapter 源路径为 .agent-spec/adapters/<skill>/project-adaptation.md，安装目标为 .agents/skills/<skill>/references/project-adaptation.md；所有 Skill 使用同一约定，包括 dev-flow。共享包不得占用该保留路径。仅在任务相关时读取。Adapter 不覆盖 Core 权限。无 Adapter 不创建空文件。

## 版本
第一阶段仅一个共享 SemVer 发行版本；Core/Skills 同步发布，不另设独立版本计数。项目适配整体一个 profile_version，涵盖 Profile、Workflow、Adapter 和 manifest；schema_version 单独管理数据格式。锁记录完整提交、发行包 SHA256、输入和输出哈希。项目升级互相独立。此简化取代 rc.2 多版本字段建议。

## 迁移
从 CAORS rc.1 提取共享方法，项目专属事实和命令迁回适配层；不得简单全局替换项目名称。旧 caors-dev-flow 仅在新 dev-flow 验收及引用迁移完成后显式移除。Granit/Gneiss 的事实待真实仓库核实。DOCUMENTATION_GUIDE.md 和 development.md 继续项目独立维护，不纳入自动覆盖。

