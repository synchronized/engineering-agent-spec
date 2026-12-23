import hashlib
import contextlib
import importlib.util
import io
import json
import re
import shlex
from pathlib import Path
import tempfile
import shutil
import sys
import unittest
from unittest.mock import patch
import zipfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools/agent_spec.py"
sys.path.insert(0, str(ROOT / "tools"))
_SPEC = importlib.util.spec_from_file_location("agent_spec_cli", CLI)
agent_spec = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(agent_spec)


def run(*args):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = agent_spec.main([str(arg) for arg in args])
    return SimpleNamespace(returncode=code, stdout=stdout.getvalue(), stderr=stderr.getvalue())


class DocumentationTests(unittest.TestCase):
    def test_guide_links_and_simple_headings(self):
        # 现行指南的相对链接与简单标题，不模拟完整 Markdown 渲染器。
        for guide in ("README.md", "docs/README.md", "docs/source-based-migration.md",
                      "examples/caors/README.md", "skills/documentation-quality-review/SKILL.md"):
            page = ROOT / guide
            for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if "://" in link or link.startswith("mailto:"):
                    continue
                with self.subTest(guide=guide, link=link):
                    path, _, anchor = link.partition("#")
                    target = page.parent / path if path else page
                    self.assertTrue(target.exists(), target)
                    if anchor:
                        headings = re.findall(r"^#{1,6} +(.+)$", target.read_text(encoding="utf-8"), re.M)
                        self.assertIn(anchor, {h.lower().replace(" ", "-") for h in headings})

    def test_current_cli_examples_parse_without_execution(self):
        parser = agent_spec.parser()
        commands = set()
        for guide in ("README.md", "docs/source-based-migration.md"):
            text = (ROOT / guide).read_text(encoding="utf-8")
            for line in text.splitlines():
                if line.startswith("python tools/agent_spec.py "):
                    with self.subTest(guide=guide, example=line):
                        args = shlex.split(line)[2:]
                        commands.add(args[0])
                        errors = io.StringIO()
                        with contextlib.redirect_stderr(errors):
                            try:
                                parser.parse_args(args)
                            except SystemExit:
                                self.fail(errors.getvalue())
        self.assertTrue({"init", "analyze", "migrate", "diff", "update", "check", "verify"} <= commands)

    def test_skill_navigation_and_installable_resources(self):
        index = (ROOT / "docs/README.md").read_text(encoding="utf-8")
        skills = set((ROOT / "skills").glob("*/SKILL.md"))
        linked = {(ROOT / "docs" / rel).resolve()
                  for rel in re.findall(r"\]\(([^)]+/SKILL\.md)\)", index)}
        self.assertEqual(skills, linked)
        for skill in skills:
            for rel in re.findall(r"\]\((references/[^)]+)\)", skill.read_text(encoding="utf-8")):
                with self.subTest(skill=skill, ref=rel):
                    self.assertTrue((skill.parent / rel).is_file())


class AgentSpecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle_tmp = tempfile.TemporaryDirectory()
        cls.bundle = Path(cls.bundle_tmp.name) / "bundle.zip"
        r = run("package", "--source", ROOT, "--output", cls.bundle)
        if r.returncode != 0:
            raise AssertionError(r.stderr + r.stdout)
        cls.digest = hashlib.sha256(cls.bundle.read_bytes()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.bundle_tmp.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.project = self.base / "project"
        self.project.mkdir()
        r = run("init", "--project", self.project, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        manifest = {
            "schema_version": 1, "project_id": "fixture",
            "profile_version": "0.1.0", "workflow_version": "0.1.0",
            "adapters": []
        }
        (self.project / ".agent-spec/manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (self.project / ".agent-spec/project-profile.md").write_text("# Fixture\n", encoding="utf-8")
        (self.project / ".agent-spec/project-workflow.md").write_text("# Workflow\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_caors_example_generates_current_workflow(self):
        project = self.base / "caors"
        shutil.copytree(ROOT / "examples/caors/.agent-spec", project / ".agent-spec")
        args = ("--project", project, "--bundle", self.bundle, "--sha256", self.digest)
        result = run("update", *args, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(run("verify", "--project", project).returncode, 0)
        preview = run("diff", *args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("新增：0；更新：0；删除：0", preview.stdout)
        workflow = (project / "AGENTS.md").read_text(encoding="utf-8")
        adapter = project / ".agents/skills/dev-flow/references/project-adaptation.md"
        self.assertIn("docs/engineering/release.md", workflow)
        self.assertIn("准备 PR", adapter.read_text(encoding="utf-8"))
        for text in (workflow, adapter.read_text(encoding="utf-8")):
            self.assertNotRegex(text, r"docs/(versions|plans|records)/")

    def test_quality_review_resources_are_installed_and_verified(self):
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest)
        result = run("update", *args, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        name = "test-quality-review"
        source = ROOT / "skills" / name
        installed = self.project / ".agents/skills" / name
        self.assertEqual((installed / "SKILL.md").read_bytes(), (source / "SKILL.md").read_bytes())
        for ref in ("metrics", "periodic-task", "report-template", "review-checklist"):
            rel = f"references/{ref}.md"
            self.assertEqual((installed / rel).read_bytes(), (source / rel).read_bytes())
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)
        template = installed / "references/report-template.md"
        template.write_text("local edit", encoding="utf-8")
        self.assertNotEqual(run("verify", "--project", self.project).returncode, 0)
        self.assertNotEqual(run("update", *args, "--apply").returncode, 0)
        self.assertEqual(template.read_text(encoding="utf-8"), "local edit")

    def test_documentation_review_bundle_preserves_references_and_adapter(self):
        self.check_installed_review("documentation-quality-review", "reader-journey.md")

    def test_build_review_bundle_preserves_references_and_adapter(self):
        self.check_installed_review("build-system-review", "incremental-cache.md")

    def test_investigation_bundle_preserves_references_and_adapter(self):
        self.check_installed_review("source-investigation", "mechanisms.md")

    def test_design_bundle_preserves_references_and_adapter(self):
        self.check_installed_review("design-evaluation", "tradeoffs.md")

    def check_installed_review(self, name, sample):
        base = self.project / ".agent-spec"
        manifest = base / "manifest.json"
        data = json.loads(manifest.read_bytes())
        data["adapters"] = [name]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        adapter = base / "adapters" / name / "project-adaptation.md"
        adapter.parent.mkdir(parents=True)
        adapter.write_bytes(b"Local policy\n")
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest)
        result = run("update", *args, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        dest = self.project / ".agents/skills" / name
        source = ROOT / "skills" / name
        for file in source.rglob("*.md"):
            self.assertEqual((dest / file.relative_to(source)).read_bytes(), file.read_bytes())
        self.assertEqual((dest / "references/project-adaptation.md").read_bytes(), adapter.read_bytes())
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)
        resource = dest / "references" / sample
        self.assertTrue(resource.is_file())
        resource.write_bytes(b"local edit")
        self.assertNotEqual(run("verify", "--project", self.project).returncode, 0)
        self.assertNotEqual(run("update", *args, "--apply").returncode, 0)
        self.assertEqual(resource.read_bytes(), b"local edit")

    def test_invalid_skill_does_not_replace_previous_bundle(self):
        source = self.base / "source"
        (source / "core").mkdir(parents=True)
        (source / "core/AGENTS.md").write_bytes(b"Core\n")
        (source / "VERSION").write_bytes(b"1.0.0\n")
        skill = source / "skills/example/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b"---\nname: example\ndescription: demo\n---\n")
        bundle = self.base / "release.zip"
        args = ("package", "--source", source, "--output", bundle)
        self.assertEqual(run(*args).returncode, 0)
        digest = bundle.with_suffix(".zip.sha256")
        original = (bundle.read_bytes(), digest.read_bytes())
        skill.write_bytes(b"---\nname: renamed\ndescription: demo\n---\n")
        result = run(*args)
        self.assertEqual(result.returncode, 2)
        self.assertIn("skills/example/SKILL.md", result.stderr)
        self.assertEqual((bundle.read_bytes(), digest.read_bytes()), original)

    def test_repeatable_bundle(self):
        other = self.base / "repeat.zip"
        result = run("package", "--source", ROOT, "--output", other)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(other.read_bytes(), self.bundle.read_bytes())
        with zipfile.ZipFile(other) as archive:
            for entry in archive.infolist():
                self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(entry.create_system, 3)
                self.assertEqual(entry.external_attr >> 16, 0o100644)

    def test_diff_is_read_only_before_and_after_install(self):
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest)

        def snapshot():
            return {p.relative_to(self.project): p.read_bytes()
                    for p in self.project.rglob("*") if p.is_file()}

        before = snapshot()
        preview = run("diff", *args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("+ AGENTS.md", preview.stdout)
        self.assertEqual(snapshot(), before)
        self.assertEqual(run("update", *args, "--apply").returncode, 0)
        installed = snapshot()
        preview = run("diff", *args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("新增：0；更新：0；删除：0", preview.stdout)
        self.assertEqual(snapshot(), installed)
        self.assertNotIn(".agent-spec/lock.json", preview.stdout)

        # 切换来源时所有托管文件相同，仍应报告锁文件变化。
        changed = run("diff", *args, "--source", "mirror/agent-spec")
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertIn("锁文件更新：.agent-spec/lock.json", changed.stdout)
        self.assertEqual(snapshot(), installed)

    def test_preview_does_not_write(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle, "--sha256", self.digest)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertFalse((self.project / "AGENTS.md").exists())
        self.assertFalse((self.project / ".agent-spec/lock.json").exists())

    def test_install_check_verify_and_idempotent(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertTrue((self.project / "AGENTS.md").read_text(encoding="utf-8").startswith("<!-- GENERATED FILE"))
        self.assertEqual(run("check", "--project", self.project).returncode, 0)
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("新增：0；更新：0；删除：0", r.stdout)

    def test_incremental_update_writes_only_changed_outputs(self):
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest, "--apply")
        self.assertEqual(run("update", *args).returncode, 0)

        def writes(*extra):
            with patch.object(agent_spec, "atomic_write", wraps=agent_spec.atomic_write) as write:
                result = run("update", *args, *extra)
                self.assertEqual(result.returncode, 0, result.stderr)
            return [call.args[0].relative_to(self.project.resolve()).as_posix()
                    for call in write.call_args_list]

        self.assertEqual(writes(), [])
        journal, lock = agent_spec.JOURNAL_REL, agent_spec.LOCK_REL
        mirror = ("--source", "mirror/spec")
        self.assertEqual(writes(*mirror), [journal, lock])
        self.assertEqual(writes(*mirror), [])
        (self.project / ".agent-spec/project-profile.md").write_bytes(b"New profile\n")
        self.assertEqual(writes(*mirror), [journal, "AGENTS.md", lock])
        entry = ".agents/skills/build-system-review/SKILL.md"
        (self.project / entry).unlink()
        self.assertEqual(writes(*mirror), [journal, entry, lock])
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)

    def test_incremental_update_rolls_back_on_lock_write_failure(self):
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest, "--apply")
        self.assertEqual(run("update", *args).returncode, 0)
        agents = self.project / "AGENTS.md"
        lock = self.project / agent_spec.LOCK_REL
        previous = agents.read_bytes(), lock.read_bytes()
        (self.project / ".agent-spec/project-profile.md").write_bytes(b"Revised\n")
        write = agent_spec.atomic_write

        def fail_lock(path, data):
            if path == lock.resolve():
                self.assertNotEqual(agents.read_bytes(), previous[0])
                raise OSError("simulated lock write failure")
            write(path, data)

        with patch.object(agent_spec, "atomic_write", side_effect=fail_lock):
            with self.assertRaisesRegex(OSError, "simulated lock write failure"):
                run("update", *args)
        self.assertEqual((agents.read_bytes(), lock.read_bytes()), previous)
        self.assertFalse((self.project / agent_spec.JOURNAL_REL).exists())
        self.assertEqual(run("update", *args).returncode, 0)
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)

    def test_removed_adapter_is_not_counted_as_update_and_drift_blocks_removal(self):
        args = ("--project", self.project, "--bundle", self.bundle, "--sha256", self.digest)
        manifest = self.project / ".agent-spec/manifest.json"
        original = manifest.read_bytes()
        data = json.loads(original)
        data["adapters"] = ["build-system-review"]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        adapter = self.project / ".agent-spec/adapters/build-system-review/project-adaptation.md"
        adapter.parent.mkdir(parents=True)
        adapter.write_bytes(b"Local policy\n")
        self.assertEqual(run("update", *args, "--apply").returncode, 0)
        installed = self.project / ".agents/skills/build-system-review/references/project-adaptation.md"
        manifest.write_bytes(original)
        installed.write_bytes(b"local change")
        self.assertEqual(run("update", *args, "--apply").returncode, 2)
        self.assertEqual(installed.read_bytes(), b"local change")
        installed.write_bytes(adapter.read_bytes())
        self.assertIn("新增：0；更新：0；删除：1", run("diff", *args).stdout)
        self.assertEqual(run("update", *args, "--apply").returncode, 0)
        self.assertFalse(installed.exists())
        self.assertTrue(adapter.exists())
        self.assertEqual(run("verify", "--project", self.project).returncode, 0)

    def test_drift_blocks_update(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        skill = next((self.project / ".agents/skills").glob("*/SKILL.md"))
        skill.write_text(skill.read_text(encoding="utf-8") + "\n# local edit\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 2)
        self.assertIn("手工修改", r.stdout + r.stderr)

    def test_existing_unmanaged_agents_blocks(self):
        (self.project / "AGENTS.md").write_text("# existing\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 2)
        self.assertIn("项目已有文件", r.stdout + r.stderr)

    def test_wrong_bundle_hash_rejected(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", "0" * 64, "--apply")
        self.assertEqual(r.returncode, 2)
        self.assertIn("SHA-256 不匹配", r.stderr)

    def test_zip_path_traversal_rejected(self):
        bad = self.base / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("../escape.txt", "oops")
        r = run("update", "--project", self.project, "--bundle", bad, "--sha256",
                hashlib.sha256(bad.read_bytes()).hexdigest())
        self.assertEqual(r.returncode, 2)
        self.assertIn("不安全的相对路径", r.stderr)

    def test_project_owned_skill_preserved(self):
        own = self.project / ".agents/skills/local-skill/SKILL.md"
        own.parent.mkdir(parents=True)
        original = b"---\nname: local-skill\ndescription: local\n---\n"
        own.write_bytes(original)
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(own.read_bytes(), original)

    def test_profile_content_drift_is_detected(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        profile = self.project / ".agent-spec/project-profile.md"
        profile.write_text("# Changed without version bump\n", encoding="utf-8")
        r = run("check", "--project", self.project)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Profile", r.stdout)

    def test_adapter_is_installed_and_locked(self):
        manifest_path = self.project / ".agent-spec/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["adapters"] = ["source-investigation"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        adapter = self.project / ".agent-spec/adapters/source-investigation/project-adaptation.md"
        adapter.parent.mkdir(parents=True)
        adapter.write_text("# Fixture source rules\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        installed = self.project / ".agents/skills/source-investigation/references/project-adaptation.md"
        self.assertEqual(installed.read_text(encoding="utf-8"), "# Fixture source rules\n")
        self.assertEqual(run("check", "--project", self.project).returncode, 0)

    def test_missing_adapter_skill_is_rejected(self):
        manifest_path = self.project / ".agent-spec/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["adapters"] = ["does-not-exist"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        adapter = self.project / ".agent-spec/adapters/does-not-exist/project-adaptation.md"
        adapter.parent.mkdir(parents=True)
        adapter.write_text("# no skill\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest)
        self.assertEqual(r.returncode, 2)
        self.assertIn("没有对应共享 Skill", r.stderr)

    def test_process_lock_blocks_concurrent_update(self):
        lock = self.project / ".agent-spec/.sync.lock"
        lock.write_text("pid=12345\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 2)
        self.assertIn("另一个同步进程", r.stderr)

    def test_interrupted_transaction_is_recovered_before_update(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        agents = self.project / "AGENTS.md"
        original = agents.read_bytes()
        agents.write_text("partially written\n", encoding="utf-8")
        import base64
        journal = {"schema_version": 1, "backups": {
            "AGENTS.md": base64.b64encode(original).decode("ascii")
        }}
        (self.project / ".agent-spec/.sync-transaction.json").write_text(json.dumps(journal), encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(agents.read_bytes(), original)
        self.assertFalse((self.project / ".agent-spec/.sync-transaction.json").exists())


    def test_workflow_content_drift_is_detected(self):
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        workflow = self.project / ".agent-spec/project-workflow.md"
        workflow.write_text("# Changed workflow without version bump\n", encoding="utf-8")
        r = run("check", "--project", self.project)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Workflow", r.stdout)

    def test_adapter_content_drift_is_detected(self):
        manifest_path = self.project / ".agent-spec/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["adapters"] = ["source-investigation"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        adapter = self.project / ".agent-spec/adapters/source-investigation/project-adaptation.md"
        adapter.parent.mkdir(parents=True)
        adapter.write_text("# Original adapter\n", encoding="utf-8")
        r = run("update", "--project", self.project, "--bundle", self.bundle,
                "--sha256", self.digest, "--apply")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        adapter.write_text("# Edited adapter without sync\n", encoding="utf-8")
        r = run("check", "--project", self.project)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Adapter", r.stdout)

    def test_shared_core_and_skills_have_no_unresolved_project_placeholder(self):
        shared_files = [ROOT / "core/AGENTS.md", *sorted((ROOT / "skills").rglob("SKILL.md"))]
        self.assertTrue(shared_files)
        for path in shared_files:
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"适合\s+当前项目", str(path))


if __name__ == "__main__":
    unittest.main()
