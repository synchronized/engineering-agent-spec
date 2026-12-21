from __future__ import annotations

import hashlib
import os
import json
import re
import subprocess
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {
    ".git", ".worktrees", "build", "build-debug", "build-release", "vendor",
    "node_modules", ".venv", "venv", ".cache", "dist", "__pycache__",
}
SHARED_SKILLS = {
    "engineering-task", "architecture-design", "technical-investigation",
    "engineering-review", "problem-framing", "source-investigation",
    "design-evaluation", "experimental-validation",
    "documentation-maintenance", "documentation-quality-review",
    "delivery-verification", "dev-flow", "test-quality-review", "build-system-review",
}
DOC_ENTRY_CANDIDATES = [
    "README.md", "DOCUMENTATION_GUIDE.md", "docs/README.md",
    "docs/guides/development.md", "docs/guides/build.md", "docs/guides/ci.md",
    "docs/guides/release.md", "docs/engineering/README.md",
    "docs/engineering/development.md", "docs/engineering/ci.md",
    "docs/engineering/release.md", "docs/roadmap.md", "CONTRIBUTING.md",
]
BUILD_FILES = [
    "CMakeLists.txt", "CMakePresets.json", "pyproject.toml", "Cargo.toml",
    "package.json", "Makefile", "meson.build", "build.zig",
]
MAX_SCAN_FILES = 10000


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(project: Path, *args: str) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(project), *args],
            stderr=subprocess.DEVNULL, text=True, timeout=5,
        ).strip()
    except Exception:
        return None


def _git_status_state(status_porcelain: str | None) -> str:
    """Distinguish a clean worktree from an unavailable Git status."""
    if status_porcelain is None:
        return "unknown"
    return "clean" if status_porcelain == "" else "dirty"


def _frontmatter(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    result: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        result[key.strip()] = value.strip().strip('"\'')
    return result


def _skill_inventory(project: Path) -> list[dict[str, Any]]:
    roots = [project / ".agents/skills", project / ".cursor/skills", project / ".codex/skills"]
    found = []
    seen = set()
    for root in roots:
        if not root.is_dir():
            continue
        for skill_file in sorted(root.rglob("SKILL.md")):
            rel = skill_file.relative_to(project).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            meta = _frontmatter(skill_file)
            folder_name = skill_file.parent.name
            name = meta.get("name", "")
            found.append({
                "path": rel,
                "folder": folder_name,
                "name": name or None,
                "description": meta.get("description", "") or None,
                "sha256": _sha(skill_file),
                "classification": "shared-name-candidate" if (name or folder_name) in SHARED_SKILLS else "project-owned-candidate",
                "frontmatter_valid": bool(name and meta.get("description") and name == folder_name),
            })
    return found


def analyze_project(project: Path) -> dict[str, Any]:
    project = project.resolve()
    if not project.is_dir():
        raise ValueError(f"项目目录不存在：{project}")
    existing_docs = [p for p in DOC_ENTRY_CANDIDATES if (project / p).is_file()]
    build_files = [p for p in BUILD_FILES if (project / p).is_file()]
    workflows = []
    workflow_root = project / ".github/workflows"
    if workflow_root.is_dir():
        workflows = sorted(
            p.relative_to(project).as_posix()
            for p in workflow_root.iterdir()
            if p.is_file() and p.suffix.lower() in {".yml", ".yaml"}
        )
    scripts = []
    scripts_root = project / "scripts"
    if scripts_root.is_dir():
        scripts = sorted(
            p.relative_to(project).as_posix()
            for p in scripts_root.rglob("*")
            if p.is_file() and not any(
                part in EXCLUDED_DIRS for part in p.relative_to(scripts_root).parts[:-1]
            )
        )[:300]

    agents = []
    for rel in ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md", ".cursor/rules", ".github/copilot-instructions.md"):
        path = project / rel
        if path.is_file():
            agents.append({"path": rel, "kind": "file", "sha256": _sha(path)})
        elif path.is_dir():
            agents.append({"path": rel, "kind": "directory"})
    # Also discover nested AGENTS.md files while pruning generated and third-party trees.
    for current, dirs, files in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        if "AGENTS.md" in files:
            path = Path(current) / "AGENTS.md"
            rel = path.relative_to(project).as_posix()
            if rel not in {item["path"] for item in agents}:
                agents.append({"path": rel, "kind": "file", "sha256": _sha(path)})

    root_entries = sorted(p.name + ("/" if p.is_dir() else "") for p in project.iterdir() if p.name not in EXCLUDED_DIRS)
    skills = _skill_inventory(project)
    shared_candidates = [s for s in skills if s["classification"] == "shared-name-candidate"]
    owned_candidates = [s for s in skills if s["classification"] == "project-owned-candidate"]

    warnings = []
    if (project / "AGENTS.md").is_file():
        warnings.append("发现现有根 AGENTS.md；迁移工具不会覆盖它，需要先审查并拆分其规则。")
    if not skills:
        warnings.append("未发现标准位置的 SKILL.md；请检查项目是否使用其他工具专属规则格式。")
    if not existing_docs:
        warnings.append("未发现常见文档入口；Project Profile 需要人工补充架构来源。")
    if _git(project, "rev-parse", "--is-inside-work-tree") != "true":
        warnings.append("项目目录不是 Git 工作树，无法记录分支和提交基线。")

    git_branch = _git(project, "branch", "--show-current")
    git_commit = _git(project, "rev-parse", "HEAD")
    git_status_porcelain = _git(project, "status", "--porcelain")
    git_status = _git_status_state(git_status_porcelain)

    return {
        "schema_version": 1,
        "project": {
            "path": str(project),
            "id_candidate": re.sub(r"[^a-z0-9-]+", "-", project.name.lower()).strip("-") or "project",
            "name_candidate": project.name,
            "git_branch": git_branch,
            "git_commit": git_commit,
            "git_status_porcelain": git_status_porcelain,
            "git_status": git_status,
        },
        "inventory": {
            "root_entries": root_entries,
            "agent_instructions": agents,
            "skills": skills,
            "shared_skill_name_candidates": shared_candidates,
            "project_skill_candidates": owned_candidates,
            "documentation_entries": existing_docs,
            "build_files": build_files,
            "ci_workflows": workflows,
            "scripts": scripts,
        },
        "warnings": warnings,
        "limitations": [
            "扫描结果只表示文件存在，不证明文档内容准确或仍然有效。",
            "Skill 名称匹配只产生候选分类，不会自动把项目 Skill 转成共享 Skill 或 Adapter。",
            "项目架构、技术约束、构建策略和发布规则必须由 Agent 阅读源码及指南后确认。",
        ],
    }



def analyze_shared_source(source: Path) -> dict[str, Any]:
    """Inspect the shared specification working tree without packaging it."""
    source = source.resolve()
    if not source.is_dir():
        raise ValueError(f"共享规范源码目录不存在：{source}")
    core = source / "core/AGENTS.md"
    version_file = source / "VERSION"
    skills_root = source / "skills"
    if not core.is_file() or not version_file.is_file() or not skills_root.is_dir():
        raise ValueError("共享源码必须包含 VERSION、core/AGENTS.md 和 skills/ 目录")
    skills = []
    seen = set()
    for skill_file in sorted(skills_root.rglob("SKILL.md")):
        # Filter only directories below skills_root. Absolute checkout ancestors
        # (for example D:/workspace/build/...) must never hide valid Skills.
        relative_parts = skill_file.relative_to(skills_root).parts
        if any(part in EXCLUDED_DIRS for part in relative_parts[:-1]):
            continue
        if skill_file.is_symlink():
            raise ValueError(f"共享 Skill 不允许使用符号链接：{skill_file}")
        skill_name = skill_file.parent.name
        if skill_name in seen:
            raise ValueError(f"共享 Skill 名称重复：{skill_name}")
        seen.add(skill_name)
        meta = _frontmatter(skill_file)
        skills.append({
            "name": skill_name,
            "path": skill_file.relative_to(source).as_posix(),
            "sha256": _sha(skill_file),
            "description": meta.get("description") or None,
            "frontmatter_valid": bool(meta.get("name") == skill_name and meta.get("description")),
        })
    if not skills:
        raise ValueError("共享源码 skills/ 下没有 SKILL.md")
    git_commit = _git(source, "rev-parse", "HEAD")
    git_status_porcelain = _git(source, "status", "--porcelain")
    git_status = _git_status_state(git_status_porcelain)
    return {
        "source_path": str(source),
        "release": version_file.read_text(encoding="utf-8").strip(),
        "git_commit": git_commit,
        "git_status_porcelain": git_status_porcelain,
        "git_status": git_status,
        "core": {"path": "core/AGENTS.md", "sha256": _sha(core)},
        "skills": skills,
        "warnings": [
            "源码扫描不等同于正式 Release 校验；请在发布前运行 package 和 verify。",
            "Skill 名称匹配只用于迁移比对候选，不代表项目 Skill 已与共享 Skill 语义等价。",
        ],
    }

def render_analysis_markdown(report: dict[str, Any]) -> str:
    project = report["project"]
    inv = report["inventory"]
    git_status_label = {
        "clean": "干净",
        "dirty": "存在未提交修改",
        "unknown": "未知（无法确认 Git 状态）",
    }.get(project.get("git_status", "unknown"), "未知（无法确认 Git 状态）")
    lines = [
        "# 项目 Agent 规范迁移分析报告", "",
        f"- 项目：{project['name_candidate']} (`{project['id_candidate']}`)",
        f"- 路径：`{project['path']}`",
        f"- Git 分支：`{project.get('git_branch') or '未知'}`",
        f"- Git Commit：`{project.get('git_commit') or '未知'}`",
        f"- 工作区：{git_status_label}", "",
        "## 扫描摘要", "",
        f"- Agent 指令入口：{len(inv['agent_instructions'])}",
        f"- Skill：{len(inv['skills'])}",
        f"- 共享 Skill 名称候选：{len(inv['shared_skill_name_candidates'])}",
        f"- 项目 Skill 候选：{len(inv['project_skill_candidates'])}",
        f"- 文档入口：{len(inv['documentation_entries'])}",
        f"- 构建文件：{len(inv['build_files'])}",
        f"- CI Workflow：{len(inv['ci_workflows'])}",
        f"- 项目脚本：{len(inv['scripts'])}", "",
        "## 现有 Agent 指令", "",
    ]
    lines += [f"- `{x['path']}` ({x['kind']})" for x in inv["agent_instructions"]] or ["- 未发现"]
    lines += ["", "## Skill 清单", ""]
    if inv["skills"]:
        lines += ["| 路径 | name | 分类候选 | frontmatter |", "|---|---|---|---|"]
        for s in inv["skills"]:
            lines.append(f"| `{s['path']}` | `{s.get('name') or '缺失'}` | {s['classification']} | {'有效' if s['frontmatter_valid'] else '需检查'} |")
    else:
        lines.append("- 未发现")
    for title, key in (("文档入口", "documentation_entries"), ("构建文件", "build_files"), ("CI Workflow", "ci_workflows"), ("脚本", "scripts")):
        lines += ["", f"## {title}", ""]
        lines += [f"- `{x}`" for x in inv[key]] or ["- 未发现"]
    lines += ["", "## 警告", ""]
    lines += [f"- {x}" for x in report["warnings"]] or ["- 无"]
    lines += ["", "## 分析限制", ""]
    lines += [f"- {x}" for x in report["limitations"]]
    lines += ["", "## 下一步人工审查", "", 
              "1. 阅读现有 AGENTS.md 和全部项目 Skill，区分共享方法与项目事实。",
              "2. 阅读架构入口、开发指南、构建、CI、发布和文档规范。",
              "3. 对照源码与脚本核实当前行为，不根据文件名推断能力。",
              "4. 决定哪些内容进入 Project Profile、Project Workflow 和 Adapter。",
              "5. 对重大架构与产品规则保留用户确认。", ""]
    return "\n".join(lines)


def create_migration_draft(project: Path, output: Path, report: dict[str, Any], project_id: str | None = None, shared_source: dict[str, Any] | None = None) -> list[Path]:
    output = output.resolve()
    if output == project.resolve() or project.resolve() in output.parents:
        raise ValueError("迁移草案输出目录必须位于项目目录之外，避免误覆盖项目文件")
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"迁移草案输出目录非空，拒绝覆盖：{output}")
    output.mkdir(parents=True, exist_ok=True)
    project_info = report["project"]
    project_id = project_id or project_info["id_candidate"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", project_id):
        raise ValueError("project_id 必须由小写字母、数字和连字符组成")
    project_info["id_candidate"] = project_id
    inventory = report["inventory"]
    manifest = {
        "schema_version": 1,
        "project_id": project_id,
        "profile_version": "0.1.0",
        "workflow_version": "0.1.0",
        "adapters": [],
    }
    profile = [
        f"# {project_info['name_candidate']} Project Profile（迁移草案）", "",
        "> 由自动扫描生成，所有事实均需 Agent 阅读源码和项目文档后核实。不要直接视为已确认架构。", "",
        "## 项目定位", "", "TODO：说明项目解决的问题、目标用户和职责边界。", "",
        "## 技术栈与平台", "", "TODO：根据构建配置、源码和 CI 核实语言标准、工具链及平台。", "",
        "## 架构入口", "",
    ]
    profile += [f"- `{x}`" for x in inventory["documentation_entries"]] or ["- TODO：补充架构文档入口。"]
    profile += ["", "## 模块职责与依赖", "", "TODO：阅读架构文档和源码后填写，不根据目录名直接推断职责。", "",
                "## 项目专项约束", "", "TODO：填写所有权、生命周期、ABI、线程、平台及产品约束。", ""]
    workflow = [
        f"# {project_info['name_candidate']} Project Workflow（迁移草案）", "",
        "> 自动扫描只列出候选入口，不代表这些命令和流程已经验证。", "",
        "## 工程规则入口", "",
    ]
    workflow += [f"- `{x}`" for x in inventory["documentation_entries"]] or ["- TODO：补充开发规范入口。"]
    workflow += ["", "## 构建与测试", ""]
    workflow += [f"- 构建文件：`{x}`" for x in inventory["build_files"]] or ["- TODO：核实构建入口。"]
    workflow += ["", "## CI", ""]
    workflow += [f"- `{x}`" for x in inventory["ci_workflows"]] or ["- TODO：核实 CI 策略。"]
    workflow += ["", "## Git、PR 与发布", "", "TODO：根据仓库设置、脚本和实际历史核实，不要假设所有流程已自动化。", ""]

    if shared_source is not None:
        shared_names = {item["name"] for item in shared_source["skills"]}
        project_names = {item.get("name") for item in inventory["skills"] if item.get("name")}
        shared_source["project_skill_name_matches"] = sorted(shared_names & project_names)
        shared_source["shared_only_skill_names"] = sorted(shared_names - project_names)
        shared_source["project_only_skill_names"] = sorted(project_names - shared_names)
        shared_source["warnings"] = list(shared_source.get("warnings", [])) + [
            "名称匹配不代表实现等价；迁移前仍须比较 Skill 内容和职责。"
        ]
    migration_markdown = render_analysis_markdown(report)
    if shared_source is not None:
        shared_git_status_label = {
            "clean": "干净",
            "dirty": "存在未提交修改",
            "unknown": "未知（无法确认 Git 状态）",
        }.get(shared_source.get("git_status", "unknown"), "未知（无法确认 Git 状态）")
        migration_markdown += (
            "\n\n## 共享规范源码\n\n"
            f"- Release：`{shared_source['release']}`\n"
            f"- Commit：`{shared_source.get('git_commit') or '未知（非 Git 工作树或无法读取）'}`\n"
            f"- 工作区：{shared_git_status_label}\n"
            f"- 共享 Skill：{len(shared_source['skills'])}\n"
            f"- 名称匹配候选：{len(shared_source['project_skill_name_matches'])}\n"
            "\n名称匹配仅为候选，不代表内容或职责等价。\n"
        )
    files = {
        output / ".agent-spec/manifest.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        output / ".agent-spec/project-profile.md": "\n".join(profile),
        output / ".agent-spec/project-workflow.md": "\n".join(workflow),
        output / "legacy-inventory.json": json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        output / "migration-report.md": migration_markdown,
    }
    if shared_source is not None:
        files[output / "shared-source-inventory.json"] = json.dumps(shared_source, ensure_ascii=False, indent=2) + "\n"
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    return list(files)
