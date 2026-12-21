#!/usr/bin/env python3
"""Engineering Agent Specification synchronizer.

Python standard library only. Project writes require an explicit --apply flag.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from contextlib import contextmanager

from project_migration import (
    analyze_project, analyze_shared_source, create_migration_draft,
    render_analysis_markdown,
)

TOOL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = TOOL_ROOT
MANIFEST_REL = ".agent-spec/manifest.json"
LOCK_REL = ".agent-spec/lock.json"
PROFILE_REL = ".agent-spec/project-profile.md"
WORKFLOW_REL = ".agent-spec/project-workflow.md"
JOURNAL_REL = ".agent-spec/.sync-transaction.json"
PROCESS_LOCK_REL = ".agent-spec/.sync.lock"
MAX_BUNDLE_FILES = 500
MAX_BUNDLE_FILE_BYTES = 8 * 1024 * 1024
MAX_BUNDLE_TOTAL_BYTES = 50 * 1024 * 1024
LOCK_SCHEMA = 1
PROJECT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


class SpecError(Exception):
    pass


def canonical_json(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_rel(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise SpecError(f"不安全的相对路径：{value!r}")
    p = PurePosixPath(value)
    if (p.is_absolute() or re.match(r"^[A-Za-z]:", value)
            or "\x00" in value or any(part in ("", ".", "..") for part in p.parts)):
        raise SpecError(f"不安全的相对路径：{value!r}")
    return p.as_posix()


def project_path(project: Path, rel: str) -> Path:
    rel = safe_rel(rel)
    target = project.joinpath(*PurePosixPath(rel).parts)
    # Reject symlinks in every existing component to prevent writes escaping the project.
    current = project
    for part in PurePosixPath(rel).parts:
        current = current / part
        if current.is_symlink():
            raise SpecError(f"托管路径包含符号链接，拒绝操作：{current}")
    try:
        target.resolve(strict=False).relative_to(project.resolve())
    except ValueError:
        raise SpecError(f"路径越出项目目录：{rel}")
    return target


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SpecError(f"文件不存在：{path}")
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SpecError(f"JSON 无效：{path}: {e}")
    if not isinstance(value, dict):
        raise SpecError(f"JSON 顶层必须是对象：{path}")
    return value


def load_project(project: Path) -> tuple[dict, bytes, bytes]:
    project = project.resolve()
    manifest_path = project_path(project, MANIFEST_REL)
    profile_path = project_path(project, PROFILE_REL)
    workflow_path = project_path(project, WORKFLOW_REL)
    manifest = read_json(manifest_path)
    if manifest.get("schema_version") != 1:
        raise SpecError("不支持的 Project Manifest schema_version")
    project_id = manifest.get("project_id")
    if not isinstance(project_id, str) or not PROJECT_ID_RE.fullmatch(project_id):
        raise SpecError("manifest.project_id 必须为小写字母、数字和连字符组成的标识")
    if not isinstance(manifest.get("profile_version"), str) or not manifest["profile_version"]:
        raise SpecError("manifest.profile_version 必须是非空字符串")
    adapters = manifest.get("adapters")
    if not isinstance(adapters, list) or any(not isinstance(x, str) or not PROJECT_ID_RE.fullmatch(x) for x in adapters):
        raise SpecError("manifest.adapters 必须是 Skill 名称数组")
    if len(set(adapters)) != len(adapters):
        raise SpecError("manifest.adapters 不得包含重复项")
    try:
        profile = profile_path.read_bytes()
        workflow = workflow_path.read_bytes()
    except FileNotFoundError as e:
        raise SpecError(f"项目 Profile/Workflow 文件缺失：{e.filename}")
    for label, data in (("project-profile.md", profile), ("project-workflow.md", workflow)):
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise SpecError(f"{label} 必须使用 UTF-8")
    return manifest, profile, workflow


def read_bundle(bundle: Path, expected_sha: str | None = None) -> tuple[dict, dict[str, bytes], str]:
    if not bundle.is_file():
        raise SpecError(f"发行包不存在：{bundle}")
    bundle_hash = sha256_file(bundle)
    if expected_sha and bundle_hash != expected_sha.lower():
        raise SpecError(f"发行包 SHA-256 不匹配：期望 {expected_sha}，实际 {bundle_hash}")
    files: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(bundle, "r") as zf:
            names = set()
            infos = zf.infolist()
            if len(infos) > MAX_BUNDLE_FILES:
                raise SpecError(f"发行包文件数量超过限制：{len(infos)}")
            total_size = 0
            for info in infos:
                if info.is_dir():
                    continue
                if info.file_size > MAX_BUNDLE_FILE_BYTES:
                    raise SpecError(f"发行包单文件超过大小限制：{info.filename}")
                total_size += info.file_size
                if total_size > MAX_BUNDLE_TOTAL_BYTES:
                    raise SpecError("发行包解压后总大小超过限制")
                name = safe_rel(info.filename)
                if name in names:
                    raise SpecError(f"ZIP 包含重复路径：{name}")
                names.add(name)
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    raise SpecError(f"ZIP 不允许包含符号链接：{name}")
                file_type = stat.S_IFMT(mode)
                if file_type not in (0, stat.S_IFREG):
                    raise SpecError(f"ZIP 不允许包含特殊文件：{name}")
                files[name] = zf.read(info)
    except zipfile.BadZipFile as e:
        raise SpecError(f"发行包不是有效 ZIP：{e}")
    manifest_bytes = files.pop("release-manifest.json", None)
    if manifest_bytes is None:
        raise SpecError("发行包缺少 release-manifest.json")
    try:
        release_manifest = json.loads(manifest_bytes.decode("utf-8"))
    except Exception as e:
        raise SpecError(f"发行清单无效：{e}")
    if not isinstance(release_manifest, dict):
        raise SpecError("发行清单顶层必须是对象")
    if release_manifest.get("schema_version") != 1:
        raise SpecError("不支持的 Release Manifest schema_version")
    release = release_manifest.get("release")
    if not isinstance(release, str) or not release:
        raise SpecError("Release Manifest 缺少 release")
    expected_files = release_manifest.get("files")
    if not isinstance(expected_files, dict):
        raise SpecError("Release Manifest files 必须是对象")
    if set(expected_files) != set(files):
        raise SpecError("Release Manifest 文件清单与 ZIP 实际内容不一致")
    for name, data in files.items():
        safe_rel(name)
        if name != "core/AGENTS.md" and not name.startswith("skills/"):
            raise SpecError(f"发行包包含非 Core/Skill 文件：{name}")
        if not SHA_RE.fullmatch(str(expected_files[name])) or sha256_bytes(data) != expected_files[name]:
            raise SpecError(f"发行包内部文件哈希不匹配：{name}")
    if "core/AGENTS.md" not in files:
        raise SpecError("发行包缺少 core/AGENTS.md")
    skill_files = [n for n in files if n.startswith("skills/") and n.endswith("/SKILL.md")]
    if not skill_files:
        raise SpecError("发行包没有 Skill")
    skill_names = set()
    for name in skill_files:
        parts = PurePosixPath(name).parts
        if len(parts) < 3:
            raise SpecError(f"Skill 路径无效：{name}")
        skill_name = parts[1]
        if not PROJECT_ID_RE.fullmatch(skill_name) or skill_name in skill_names:
            raise SpecError(f"Skill 名称无效或重复：{skill_name}")
        skill_names.add(skill_name)
        text = files[name].decode("utf-8")
        if not re.search(r"(?m)^name:\s*" + re.escape(skill_name) + r"\s*$", text):
            raise SpecError(f"Skill frontmatter name 与目录不一致：{name}")
        if not re.search(r"(?m)^description:\s*\S", text):
            raise SpecError(f"Skill 缺少 description：{name}")
    return release_manifest, files, bundle_hash


def render_agents(core: bytes, profile: bytes, workflow: bytes, project_id: str) -> bytes:
    for data in (core, profile, workflow):
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise SpecError("AGENTS.md 输入必须是 UTF-8")
    chunks = [
        "<!-- GENERATED FILE — DO NOT EDIT -->",
        "<!-- Source: engineering-agent-spec -->",
        "<!-- Project: " + project_id + " -->",
        "",
        core.decode("utf-8").strip(),
        "",
        "# 项目上下文",
        "",
        profile.decode("utf-8").strip(),
        "",
        "# 项目工程约束",
        "",
        workflow.decode("utf-8").strip(),
        "",
    ]
    return ("\n".join(chunks)).encode("utf-8")


def get_git_commit(source: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
    except Exception:
        return None


def build_desired(project: Path, manifest: dict, profile: bytes, workflow: bytes,
                  release_manifest: dict, bundle_files: dict[str, bytes]) -> dict[str, bytes]:
    desired: dict[str, bytes] = {}
    core = bundle_files["core/AGENTS.md"]
    desired["AGENTS.md"] = render_agents(core, profile, workflow, manifest["project_id"])
    for name, data in bundle_files.items():
        if name.startswith("skills/"):
            rel = name[len("skills/"):]
            desired[safe_rel(".agents/skills/" + rel)] = data
    for skill in manifest["adapters"]:
        adapter_rel = safe_rel(f".agent-spec/adapters/{skill}/project-adaptation.md")
        adapter_path = project_path(project, adapter_rel)
        if not adapter_path.is_file():
            raise SpecError(f"manifest 声明了 Adapter，但文件不存在：{adapter_rel}")
        adapter_data = adapter_path.read_bytes()
        try:
            adapter_data.decode("utf-8")
        except UnicodeDecodeError:
            raise SpecError(f"Adapter 必须使用 UTF-8：{adapter_rel}")
        skill_entry = safe_rel(f".agents/skills/{skill}/SKILL.md")
        if skill_entry not in desired:
            raise SpecError(f"manifest 指定的 Adapter 没有对应共享 Skill：{skill}")
        target = safe_rel(f".agents/skills/{skill}/references/project-adaptation.md")
        desired[target] = adapter_data
    return desired


def load_lock(project: Path) -> dict | None:
    path = project_path(project, LOCK_REL)
    if not path.exists():
        return None
    lock = read_json(path)
    if lock.get("schema_version") != LOCK_SCHEMA or not isinstance(lock.get("files"), dict):
        raise SpecError("lock.json 格式无效或 schema_version 不受支持")
    for rel, digest in lock["files"].items():
        safe_rel(rel)
        if not isinstance(digest, str) or not SHA_RE.fullmatch(digest):
            raise SpecError(f"lock.json 中的哈希无效：{rel}")
    return lock


@contextmanager
def exclusive_project_lock(project: Path):
    """Best-effort cross-platform exclusive lock using atomic file creation."""
    lock_path = project_path(project, PROCESS_LOCK_REL)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            owner = lock_path.read_text(encoding="utf-8").strip()
        except Exception:
            owner = "owner unknown"
        raise SpecError(f"项目正在被另一个同步进程操作，或存在遗留锁：{owner}。确认没有同步进程后再删除 {PROCESS_LOCK_REL}")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(f"pid={os.getpid()}\n")
            stream.flush()
            os.fsync(stream.fileno())
        yield
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def recover_transaction(project: Path) -> None:
    journal_path = project_path(project, JOURNAL_REL)
    if not journal_path.exists():
        return
    journal = read_json(journal_path)
    entries = journal.get("backups")
    if not isinstance(entries, dict):
        raise SpecError("发现损坏的同步事务日志，需人工检查：" + str(journal_path))
    for rel, backup in entries.items():
        target = project_path(project, rel)
        if backup is None:
            if target.exists():
                if target.is_dir():
                    raise SpecError(f"事务恢复遇到目录冲突：{rel}")
                target.unlink()
        else:
            data = base64.b64decode(backup, validate=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".restore-tmp")
            tmp.write_bytes(data)
            os.replace(tmp, target)
    journal_path.unlink()
    print("已恢复上次未完成的同步事务。")


def file_hash_or_none(path: Path) -> str | None:
    return sha256_file(path) if path.is_file() else None


def inspect_state(project: Path, desired: dict[str, bytes], lock: dict | None) -> tuple[list[str], list[str], list[str]]:
    managed = lock["files"] if lock else {}
    conflicts, additions, changes = [], [], []
    for rel, data in desired.items():
        path = project_path(project, rel)
        current = file_hash_or_none(path)
        expected_old = managed.get(rel)
        if current is None:
            additions.append(rel)
        elif expected_old is None:
            # Existing untracked files are not overwritten, even if they happen to look similar.
            conflicts.append(f"{rel}（项目已有文件，不在旧 lock 管理范围内）")
        elif current != expected_old:
            conflicts.append(f"{rel}（托管文件已被手工修改）")
        elif current != sha256_bytes(data):
            changes.append(rel)
    for rel, old_hash in managed.items():
        if rel not in desired:
            path = project_path(project, rel)
            current = file_hash_or_none(path)
            if current is not None and current != old_hash:
                conflicts.append(f"{rel}（待移除的旧托管文件已被修改）")
    return conflicts, additions, changes


def project_input_hashes(project: Path, project_manifest: dict) -> dict[str, str]:
    inputs = {
        MANIFEST_REL: project_path(project, MANIFEST_REL).read_bytes(),
        PROFILE_REL: project_path(project, PROFILE_REL).read_bytes(),
        WORKFLOW_REL: project_path(project, WORKFLOW_REL).read_bytes(),
    }
    for skill in project_manifest["adapters"]:
        rel = safe_rel(f".agent-spec/adapters/{skill}/project-adaptation.md")
        inputs[rel] = project_path(project, rel).read_bytes()
    return {rel: sha256_bytes(data) for rel, data in sorted(inputs.items())}


def make_lock(project_manifest: dict, release_manifest: dict, bundle_hash: str,
              desired: dict[str, bytes], source: str, project: Path) -> dict:
    files = {rel: sha256_bytes(data) for rel, data in sorted(desired.items())}
    files_sha = sha256_bytes(canonical_json(files))
    agent_spec = {
        "release": release_manifest["release"],
        "source": source,
        "bundle_sha256": bundle_hash,
        "files_sha256": files_sha
    }
    if release_manifest.get("source_commit"):
        agent_spec["commit"] = release_manifest["source_commit"]
    return {
        "schema_version": 1,
        "agent_spec": agent_spec,
        "project": {
            "id": project_manifest["project_id"],
            "profile_version": project_manifest["profile_version"],
            "workflow_version": project_manifest.get("workflow_version"),
            "adapters": sorted(project_manifest["adapters"])
        },
        "inputs": project_input_hashes(project, project_manifest),
        "files": files
    }


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def apply_transaction(project: Path, writes: dict[str, bytes], deletes: list[str], lock_data: bytes) -> None:
    # lock.json is written last; it describes only the final managed state.
    all_paths = sorted(set(writes) | set(deletes) | {LOCK_REL})
    backups = {}
    for rel in all_paths:
        path = project_path(project, rel)
        backups[rel] = base64.b64encode(path.read_bytes()).decode("ascii") if path.is_file() else None
    journal = {"schema_version": 1, "backups": backups}
    journal_path = project_path(project, JOURNAL_REL)
    atomic_write(journal_path, canonical_json(journal))
    try:
        for rel in deletes:
            path = project_path(project, rel)
            if path.exists():
                path.unlink()
        for rel, data in sorted(writes.items()):
            atomic_write(project_path(project, rel), data)
        atomic_write(project_path(project, LOCK_REL), lock_data)
        journal_path.unlink()
    except Exception:
        recover_transaction(project)
        raise


def project_context(project: Path, allow_locked: bool = False):
    project = project.resolve()
    if not project.is_dir():
        raise SpecError(f"项目目录不存在：{project}")
    if not allow_locked and project_path(project, PROCESS_LOCK_REL).exists():
        raise SpecError("项目正在执行同步，当前只读操作暂不可用")
    if project_path(project, JOURNAL_REL).exists():
        raise SpecError("检测到未完成的同步事务；请运行 update --apply，在项目锁保护下先恢复事务")
    manifest, profile, workflow = load_project(project)
    return project, manifest, profile, workflow


def cmd_init(args) -> int:
    project = Path(args.project).resolve()
    if not project.is_dir():
        raise SpecError(f"项目目录不存在：{project}")
    if not args.apply:
        print("预览：将创建 .agent-spec/manifest.json、project-profile.md、project-workflow.md。")
        print("使用 --apply 才会写入。")
        return 0
    with exclusive_project_lock(project):
        base = project / ".agent-spec"
        if base.exists() and any(child.name != Path(PROCESS_LOCK_REL).name for child in base.iterdir()):
            raise SpecError(".agent-spec 已存在且非空；拒绝覆盖")
        if (project / "AGENTS.md").exists():
            raise SpecError("项目已有 AGENTS.md。请先人工迁移到 Project Profile/Workflow；init 不会覆盖。")
        template = TOOL_ROOT / "templates/project/.agent-spec"
        if not template.is_dir():
            raise SpecError("共享仓库缺少 templates/project/.agent-spec")
        shutil.copytree(template, base, dirs_exist_ok=True)
        print(f"已创建项目适配骨架：{base}")
        print("请编辑 manifest.json、project-profile.md 和 project-workflow.md 后再执行 update。")
    return 0


def cmd_package(args) -> int:
    source = Path(args.source).resolve()
    version_file = source / "VERSION"
    if not version_file.is_file():
        raise SpecError("共享源码目录缺少 VERSION")
    version = version_file.read_text(encoding="utf-8").strip()
    if args.release and args.release != version:
        raise SpecError(f"--release {args.release} 与 VERSION {version} 不一致")
    files = {}
    core = source / "core/AGENTS.md"
    if not core.is_file():
        raise SpecError("缺少 core/AGENTS.md")
    files["core/AGENTS.md"] = core.read_bytes()
    skills_dir = source / "skills"
    for path in sorted(skills_dir.rglob("*")):
        if path.is_symlink():
            raise SpecError(f"共享 Skill 源码不允许包含符号链接：{path}")
        if path.is_file():
            rel = path.relative_to(source).as_posix()
            files[rel] = path.read_bytes()
    if not any(n.endswith("/SKILL.md") for n in files):
        raise SpecError("skills/ 下没有 SKILL.md")
    for rel, data in files.items():
        safe_rel(rel)
        data.decode("utf-8")
    release_manifest = {
        "schema_version": 1,
        "release": version,
        "source_commit": get_git_commit(source),
        "files": {rel: sha256_bytes(data) for rel, data in sorted(files.items())}
    }
    out = Path(args.output).resolve() if args.output else source / "dist" / f"engineering-agent-spec-v{version}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    files["release-manifest.json"] = canonical_json(release_manifest)
    with tempfile.TemporaryDirectory(dir=out.parent) as staging:
        tmp = Path(staging) / "bundle.zip"
        with zipfile.ZipFile(tmp, "w") as zf:
            for rel, data in sorted(files.items()):
                # ZipInfo 默认使用 ZIP 纪元，避免引入打包时刻和宿主平台差异。
                entry = zipfile.ZipInfo(rel)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                zf.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
        # 使用安装端的完整校验，避免用无法读取的包替换上次产物。
        _, _, digest = read_bundle(tmp)
        os.replace(tmp, out)
    sidecar = out.with_suffix(out.suffix + ".sha256")
    sidecar.write_text(digest + "  " + out.name + "\n", encoding="ascii", newline="\n")
    print(f"已生成：{out}")
    print(f"SHA-256：{digest}")
    return 0


def cmd_check(args) -> int:
    project, manifest, profile, workflow = project_context(Path(args.project))
    lock = load_lock(project)
    if lock is None:
        print("未安装共享规范：缺少 .agent-spec/lock.json")
        print(f"项目：{manifest['project_id']}；Profile：{manifest['profile_version']}")
        return 1
    issues = []
    if lock.get("project", {}).get("id") != manifest["project_id"]:
        issues.append("lock 中的 project_id 与 manifest 不一致")
    if lock.get("project", {}).get("profile_version") != manifest["profile_version"]:
        issues.append("Project Profile 已变化，需要重新 render/update")
    if lock.get("project", {}).get("workflow_version") != manifest.get("workflow_version"):
        issues.append("Project Workflow 版本已变化，需要重新 render/update")
    if sorted(lock.get("project", {}).get("adapters", [])) != sorted(manifest["adapters"]):
        issues.append("Adapter 列表已变化，需要重新 update")
    try:
        current_inputs = project_input_hashes(project, manifest)
    except (OSError, SpecError) as e:
        issues.append(f"项目输入文件无法读取：{e}")
        current_inputs = {}
    if current_inputs != lock.get("inputs", {}):
        issues.append("Project Manifest/Profile/Workflow/Adapter 内容已变化，需要重新 update")
    for rel, expected in lock["files"].items():
        path = project_path(project, rel)
        actual = file_hash_or_none(path)
        if actual is None:
            issues.append(f"托管文件缺失：{rel}")
        elif actual != expected:
            issues.append(f"托管文件漂移：{rel}")
    if issues:
        print("\n".join("- " + x for x in issues))
        return 1
    print(f"规范安装正常：{lock['agent_spec']['release']}；项目：{manifest['project_id']}")
    print(f"托管文件：{len(lock['files'])}")
    return 0


def prepare_update(args):
    project, manifest, profile, workflow = project_context(Path(args.project), allow_locked=args.apply)
    if not args.bundle:
        raise SpecError("需要指定 --bundle")
    if args.apply and not args.sha256:
        raise SpecError("执行 update --apply 必须提供可信的 --sha256")
    release_manifest, bundle_files, bundle_hash = read_bundle(Path(args.bundle), args.sha256)
    desired = build_desired(project, manifest, profile, workflow, release_manifest, bundle_files)
    lock = load_lock(project)
    conflicts, additions, changes = inspect_state(project, desired, lock)
    if conflicts:
        print("发现冲突，停止：")
        for item in conflicts:
            print("  - " + item)
        raise SpecError("请先将项目定制迁移到 Adapter，或处理托管文件漂移")
    old_managed = set(lock["files"]) if lock else set()
    deletes = sorted(old_managed - set(desired))
    new_lock = make_lock(manifest, release_manifest, bundle_hash, desired, args.source, project)
    print(f"目标 Release：{release_manifest['release']}")
    print(f"项目：{manifest['project_id']}；Profile：{manifest['profile_version']}")
    print(f"新增：{len(additions)}；更新：{len(changes)}；删除：{len(deletes)}")
    if lock is None:
        print(f"锁文件新增：{LOCK_REL}")
    elif lock != new_lock:
        print(f"锁文件更新：{LOCK_REL}（{lock['agent_spec']['release']} → {release_manifest['release']}）")
    for rel in additions:
        print("  + " + rel)
    for rel in changes:
        print("  ~ " + rel)
    for rel in deletes:
        print("  - " + rel)
    if args.apply:
        writes = {rel: desired[rel] for rel in additions + changes}
        if writes or deletes or lock != new_lock:
            apply_transaction(project, writes, deletes, canonical_json(new_lock))
        print("同步完成。")
    else:
        print("仅预览，未修改项目文件。添加 --apply 执行写入。")
    return 0


def cmd_diff(args) -> int:
    return prepare_update(args)


def cmd_update(args) -> int:
    if not args.apply:
        print("update 默认仅预览；添加 --apply 才会写入。")
        return prepare_update(args)
    project = Path(args.project).resolve()
    with exclusive_project_lock(project):
        recover_transaction(project)
        return prepare_update(args)


def cmd_render(args) -> int:
    project, manifest, profile, workflow = project_context(Path(args.project))
    if not args.bundle:
        raise SpecError("render 需要 --bundle，以读取指定版本的 Core")
    release_manifest, files, bundle_hash = read_bundle(Path(args.bundle), args.sha256)
    core = files["core/AGENTS.md"]
    output = render_agents(core, profile, workflow, manifest["project_id"])
    if args.output:
        Path(args.output).write_bytes(output)
        print(f"已写入预览文件：{args.output}")
    else:
        sys.stdout.buffer.write(output)
    return 0


def cmd_verify(args) -> int:
    project, manifest, profile, workflow = project_context(Path(args.project))
    lock = load_lock(project)
    if lock is None:
        raise SpecError("缺少 lock.json；项目尚未安装共享规范")
    errors = []
    for rel, expected in lock["files"].items():
        path = project_path(project, rel)
        actual = file_hash_or_none(path)
        if actual != expected:
            errors.append(f"哈希不匹配：{rel}")
    try:
        if project_input_hashes(project, manifest) != lock.get("inputs", {}):
            errors.append("项目 Manifest/Profile/Workflow/Adapter 输入哈希不匹配")
    except (OSError, SpecError) as e:
        errors.append(f"项目输入文件无法读取：{e}")
    agents = project / "AGENTS.md"
    if not agents.is_file() or not agents.read_text(encoding="utf-8").startswith("<!-- GENERATED FILE"):
        errors.append("AGENTS.md 缺少生成文件标记")
    for rel in lock["files"]:
        if rel.startswith(".agents/skills/") and rel.endswith("/SKILL.md"):
            skill = project_path(project, rel)
            if skill.is_file():
                text = skill.read_text(encoding="utf-8")
                skill_name = PurePosixPath(rel).parts[2]
                if not re.search(r"(?m)^name:\s*" + re.escape(skill_name) + r"\s*$", text):
                    errors.append(f"共享 Skill name 与目录不一致：{rel}")
    if errors:
        print("\n".join("- " + e for e in errors))
        return 1
    print(f"验证通过：Release {lock['agent_spec']['release']}；{len(lock['files'])} 个托管文件")
    return 0



def cmd_analyze(args) -> int:
    project = Path(args.project).resolve()
    try:
        report = analyze_project(project)
    except ValueError as e:
        raise SpecError(str(e)) from e
    if args.format == "markdown":
        output = render_analysis_markdown(report)
    else:
        output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        target = Path(args.output).resolve()
        try:
            target.relative_to(project)
        except ValueError:
            pass
        else:
            raise SpecError("分析报告输出必须位于项目目录之外，保持扫描只读")
        if target.exists():
            raise SpecError(f"输出文件已存在，拒绝覆盖：{target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(output, encoding="utf-8", newline="\n")
        print(f"分析报告已生成：{target}")
    else:
        print(output, end="")
    return 0


def cmd_migrate(args) -> int:
    project = Path(args.project).resolve()
    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    try:
        output.relative_to(source)
    except ValueError:
        pass
    else:
        raise SpecError("迁移草案输出不能位于共享规范源码目录内")
    try:
        project_report = analyze_project(project)
        shared_report = analyze_shared_source(source)
        generated = create_migration_draft(
            project, output, project_report, args.project_id, shared_report
        )
    except ValueError as e:
        raise SpecError(str(e)) from e
    print(f"迁移草案已生成：{output}")
    print(f"共享规范：{shared_report['release']}；Skill：{len(shared_report['skills'])}")
    print(f"项目 Skill：{len(project_report['inventory']['skills'])}")
    print("生成文件：")
    for path in generated:
        print(f"  - {path.relative_to(output).as_posix()}")
    print("注意：这是待审查草案，不会修改项目原文件，也不会自动认定规则等价。")
    return 0

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Engineering Agent Specification 管理工具")
    sub = p.add_subparsers(dest="command", required=True)

    q = sub.add_parser("analyze", help="只读扫描已有项目的 Agent 规范和工程入口")
    q.add_argument("--project", required=True)
    q.add_argument("--format", choices=("json", "markdown"), default="json")
    q.add_argument("--output")
    q.set_defaults(func=cmd_analyze)

    q = sub.add_parser("migrate", help="直接读取项目和共享仓库源码，生成迁移草案")
    q.add_argument("--project", required=True)
    q.add_argument("--source", default=str(TOOL_ROOT), help="共享规范仓库源码目录")
    q.add_argument("--project-id")
    q.add_argument("--output", required=True)
    q.set_defaults(func=cmd_migrate)

    q = sub.add_parser("init", help="初始化项目适配目录")
    q.add_argument("--project", required=True)
    q.add_argument("--apply", action="store_true")
    q.set_defaults(func=cmd_init)

    q = sub.add_parser("package", help="从共享规范源码生成版本化 ZIP")
    q.add_argument("--source", default=str(TOOL_ROOT))
    q.add_argument("--release")
    q.add_argument("--output")
    q.set_defaults(func=cmd_package)

    for command, func in (("check", cmd_check), ("diff", cmd_diff), ("update", cmd_update)):
        q = sub.add_parser(command)
        q.add_argument("--project", required=True)
        if command != "check":
            q.add_argument("--bundle", required=True)
            q.add_argument("--sha256")
            q.add_argument("--source", default="synchronized/engineering-agent-spec")
            if command == "update":
                q.add_argument("--apply", action="store_true")
            else:
                q.set_defaults(apply=False)
        q.set_defaults(func=func)

    q = sub.add_parser("render", help="生成 AGENTS.md 预览")
    q.add_argument("--project", required=True)
    q.add_argument("--bundle", required=True)
    q.add_argument("--sha256")
    q.add_argument("--output")
    q.set_defaults(func=cmd_render)

    q = sub.add_parser("verify", help="验证已安装文件和 lock")
    q.add_argument("--project", required=True)
    q.set_defaults(func=cmd_verify)
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except SpecError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
