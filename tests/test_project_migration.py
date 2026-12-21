import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "tools"))
from project_migration import (
    _git_status_state, analyze_project, analyze_shared_source,
    create_migration_draft, render_analysis_markdown,
)
from agent_spec import main


class SourceMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.project = self.base / "sample-project"
        self.source = self.base / "shared-spec"
        self.output = self.base / "migration-draft"
        self.project.mkdir()
        (self.project / "README.md").write_text("# Sample\n", encoding="utf-8")
        (self.project / "CMakeLists.txt").write_text("project(sample)\n", encoding="utf-8")
        skill = self.project / ".agents/skills/engineering-task/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: engineering-task\ndescription: local task\n---\n", encoding="utf-8")

        (self.source / "core").mkdir(parents=True)
        (self.source / "skills/engineering-task").mkdir(parents=True)
        (self.source / "VERSION").write_text("1.0.0-test\n", encoding="utf-8")
        (self.source / "core/AGENTS.md").write_text("# Shared Core\n", encoding="utf-8")
        (self.source / "skills/engineering-task/SKILL.md").write_text(
            "---\nname: engineering-task\ndescription: shared task\n---\n", encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_discovers_guides_and_engineering_documents(self):
        entries = ["docs/guides/build.md", "docs/guides/development.md",
                   "docs/engineering/README.md", "docs/engineering/development.md",
                   "docs/engineering/ci.md", "docs/engineering/release.md"]
        for name in entries:
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Guide\n", encoding="utf-8")
        found = analyze_project(self.project)["inventory"]["documentation_entries"]
        self.assertTrue(set(entries).issubset(found))
        self.assertNotIn("docs/guides/release.md", found)

    def test_analyze_shared_source_reads_worktree_without_bundle(self):
        result = analyze_shared_source(self.source)
        self.assertEqual(result["release"], "1.0.0-test")
        self.assertEqual([x["name"] for x in result["skills"]], ["engineering-task"])
        self.assertEqual(result["core"]["path"], "core/AGENTS.md")

    def test_migrate_direct_source_creates_draft_and_does_not_modify_project(self):
        def snapshot():
            return {p.relative_to(self.project): p.read_bytes()
                    for p in self.project.rglob("*") if p.is_file()}

        before = snapshot()
        project_report = analyze_project(self.project)
        shared_report = analyze_shared_source(self.source)
        files = create_migration_draft(
            self.project, self.output, project_report, "sample-project", shared_report
        )
        self.assertTrue((self.output / ".agent-spec/manifest.json").is_file())
        self.assertTrue((self.output / "shared-source-inventory.json").is_file())
        self.assertIn("1.0.0-test", (self.output / "migration-report.md").read_text(encoding="utf-8"))
        self.assertEqual(snapshot(), before)
        self.assertEqual(len(files), 6)

    def test_migrate_cli_uses_source_not_bundle(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main([
                "migrate", "--project", str(self.project), "--source", str(self.source),
                "--project-id", "sample-project", "--output", str(self.output)
            ])
        self.assertEqual(code, 0, stderr.getvalue() + stdout.getvalue())
        self.assertTrue((self.output / "shared-source-inventory.json").is_file())
        self.assertNotIn("--bundle", stdout.getvalue())

    def test_analyze_cli_outputs_json_without_bundle(self):
        output = self.base / "analysis.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["analyze", "--project", str(self.project), "--output", str(output)])
        self.assertEqual(code, 0, stderr.getvalue() + stdout.getvalue())
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["project"]["name_candidate"], "sample-project")
        self.assertEqual(len(data["inventory"]["skills"]), 1)

    def test_migrate_source_inventory_records_commit_and_dirty_state_fields(self):
        shared = analyze_shared_source(self.source)
        self.assertIn("git_commit", shared)
        self.assertIn("git_status_porcelain", shared)

    def test_migration_distinguishes_shared_matches_and_local_skills(self):
        for name in ("build-system-review", "documentation-quality-review", "test-quality-review", "local-only"):
            path = self.project / ".agents/skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text(f"---\nname: {name}\ndescription: custom\n---\n", encoding="utf-8")
        report = analyze_project(self.project)
        kinds = {s["name"]: s["classification"] for s in report["inventory"]["skills"]}
        self.assertEqual(kinds["build-system-review"], "shared-name-candidate")
        self.assertEqual(kinds["test-quality-review"], "shared-name-candidate")
        self.assertEqual(kinds["documentation-quality-review"], "shared-name-candidate")
        self.assertEqual(kinds["local-only"], "project-owned-candidate")
        create_migration_draft(self.project, self.output, report, "sample", analyze_shared_source(ROOT))
        inventory = json.loads((self.output / "shared-source-inventory.json").read_bytes())
        self.assertEqual(inventory["project_skill_name_matches"],
                         ["build-system-review", "documentation-quality-review", "engineering-task", "test-quality-review"])
        self.assertEqual(inventory["project_only_skill_names"], ["local-only"])

    def test_analyze_cli_rejects_output_inside_project(self):
        output = self.project / "analysis.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["analyze", "--project", str(self.project), "--output", str(output)])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())

    def test_migrate_cli_rejects_output_inside_shared_source(self):
        output = self.source / "migration-draft"
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main([
                "migrate", "--project", str(self.project), "--source", str(self.source),
                "--output", str(output)
            ])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())

    def test_migrate_rejects_output_inside_project(self):
        report = analyze_project(self.project)
        shared = analyze_shared_source(self.source)
        with self.assertRaisesRegex(ValueError, "项目目录之外"):
            create_migration_draft(self.project, self.project / "draft", report, shared_source=shared)

    def test_invalid_shared_source_is_rejected(self):
        bad_source = self.base / "not-a-spec"
        bad_source.mkdir()
        with self.assertRaisesRegex(ValueError, "必须包含 VERSION"):
            analyze_shared_source(bad_source)

    def test_nonempty_output_is_not_overwritten(self):
        self.output.mkdir()
        (self.output / "keep.txt").write_text("keep", encoding="utf-8")
        report = analyze_project(self.project)
        shared = analyze_shared_source(self.source)
        with self.assertRaisesRegex(ValueError, "拒绝覆盖"):
            create_migration_draft(self.project, self.output, report, shared_source=shared)
        self.assertEqual((self.output / "keep.txt").read_text(encoding="utf-8"), "keep")


    def test_shared_source_scan_works_when_checkout_parent_is_named_build(self):
        nested_source = self.base / "build" / "workspace" / "engineering-agent-spec"
        (nested_source / "core").mkdir(parents=True)
        (nested_source / "skills/source-investigation").mkdir(parents=True)
        (nested_source / "VERSION").write_text("1.0.0-test\n", encoding="utf-8")
        (nested_source / "core/AGENTS.md").write_text("# Core\n", encoding="utf-8")
        (nested_source / "skills/source-investigation/SKILL.md").write_text(
            "---\nname: source-investigation\ndescription: inspect source\n---\n",
            encoding="utf-8",
        )
        result = analyze_shared_source(nested_source)
        self.assertEqual([item["name"] for item in result["skills"]], ["source-investigation"])

    def test_project_script_inventory_works_when_checkout_parent_is_named_build(self):
        nested_project = self.base / "build" / "workspace" / "sample-project"
        (nested_project / "scripts").mkdir(parents=True)
        (nested_project / "README.md").write_text("# Sample\n", encoding="utf-8")
        (nested_project / "scripts/check.py").write_text("print('ok')\n", encoding="utf-8")
        result = analyze_project(nested_project)
        self.assertEqual(result["inventory"]["scripts"], ["scripts/check.py"])


    def test_git_worktree_status_distinguishes_clean_dirty_and_unknown(self):
        self.assertEqual(_git_status_state(""), "clean")
        self.assertEqual(_git_status_state(" M README.md"), "dirty")
        self.assertEqual(_git_status_state(None), "unknown")

    def test_non_git_project_report_does_not_claim_clean_worktree(self):
        report = analyze_project(self.project)
        self.assertEqual(report["project"]["git_status"], "unknown")
        markdown = render_analysis_markdown(report)
        self.assertIn("未知（无法确认 Git 状态）", markdown)

    def test_migration_report_records_shared_source_worktree_state(self):
        shared = analyze_shared_source(self.source)
        report = analyze_project(self.project)
        create_migration_draft(self.project, self.output, report, "sample-project", shared)
        markdown = (self.output / "migration-report.md").read_text(encoding="utf-8")
        self.assertIn("- 工作区：未知（无法确认 Git 状态）", markdown)


if __name__ == "__main__":
    unittest.main()
