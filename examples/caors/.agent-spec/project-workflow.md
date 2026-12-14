## CAORS 工程约束

默认不直接在 main 开发；main 是唯一长期主线，独立任务从最新 origin/main 开始，分支与 PR 规则见 docs/guides/development.md。附加工作树位于主检出 .worktrees/<主题>。Ninja + MSVC 在普通 PowerShell 使用 scripts/msvc.ps1；OOM 降低并行度（-Jobs 1 或 -j 1）。构建见 docs/guides/build.md，CI 见 docs/guides/ci.md；普通 push/PR 不默认触发完整矩阵，高风险变更专项验证。性能见 docs/guides/benchmarking.md。版本唯一来源 cmake/caors_version.cmake；功能先合入 main，release 分支仅版本收口。发布见 docs/guides/release.md 与 docs/checklists/release-readiness.md；当前 release/publish 自动化不得假定存在。文档正文按 DOCUMENTATION_GUIDE.md 分类，docs 根仅 README.md 和 roadmap.md。复杂仓库操作使用 dev-flow。
