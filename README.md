# Engineering Agent Specification

- 版本：v1.0.0-rc.5
- 状态：同步工具原型（Release Candidate）
- 许可证：MIT
- 共享仓库建议：`synchronized/engineering-agent-spec`

## 本版本内容

1. 通用 Agent Core 和 11 个共享 Skills。
2. CAORS Project Profile、Workflow 和项目 Adapter 示例。
3. Project Manifest、Lock Schema 和项目模板。
4. Python 标准库同步 CLI：`tools/agent_spec.py`。
5. 自动化测试：`tests/test_agent_spec.py`（12 个用例）。

## 快速开始

```sh
# 运行工具测试
python -m unittest discover -s tests -v

# 生成共享规范 ZIP
python tools/agent_spec.py package
# 输出 dist/engineering-agent-spec-v1.0.0-rc.5.zip 及 .sha256 摘要

# 初始化项目适配目录（先预览）
python tools/agent_spec.py init --project ../my-project

# 确认后创建模板
python tools/agent_spec.py init --project ../my-project --apply

# 编辑 .agent-spec/manifest.json、project-profile.md 和 project-workflow.md
# 再使用可信 SHA-256 预览和安装
python tools/agent_spec.py update --project ../my-project --bundle dist/engineering-agent-spec-v1.0.0-rc.5.zip --sha256 <sha256>
python tools/agent_spec.py update --project ../my-project --bundle dist/engineering-agent-spec-v1.0.0-rc.5.zip --sha256 <sha256> --apply

python tools/agent_spec.py check --project ../my-project
python tools/agent_spec.py verify --project ../my-project
```

`update` 默认只预览。实际写入必须同时提供可信 `--sha256` 和 `--apply`。

## 当前限制

- 当前为本地 ZIP 安装原型，不负责从 GitHub 自动下载。
- SHA-256 用于完整性校验，不是数字签名；必须从可信发布渠道取得摘要。
- Profile、Workflow 和 Adapter 内容纳入 lock 输入哈希检查。
- 同步具备异常回滚、遗留事务恢复和项目级互斥锁，但不声称对整个多文件树具有文件系统级原子性。
- 进程被强制终止可能留下 `.sync.lock`，需确认无活动同步进程后人工清理。
- Cursor / Codex 客户端发现和调用尚未实测。
- CAORS 示例 Profile/Adapter 仍需在真实 CAORS 仓库验证。
- 尚未创建 GitHub 共享仓库或向任何项目执行同步。
