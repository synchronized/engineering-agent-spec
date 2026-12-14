# 同步工具实现说明 v1.0.0-rc.5

## 当前实现范围

`tools/agent_spec.py` 使用 Python 标准库实现：

- `init`：创建项目适配模板，默认只预览。
- `package`：从共享源码生成带内部文件 SHA-256 清单的 ZIP 和 `.sha256` 摘要文件。
- `check`：检查锁文件、项目版本、Profile/Workflow/Adapter 输入哈希和托管文件漂移。
- `diff`：预览指定 ZIP 的安装差异。
- `update`：显式安装指定 ZIP；默认只预览，写入必须同时提供 `--apply` 和可信 `--sha256`。
- `render`：生成 AGENTS.md 预览，可输出到 stdout 或指定预览文件。
- `verify`：检查托管文件哈希、生成标记和 Skill 名称。

## 安全模型

- ZIP 路径进行相对路径校验，拒绝路径穿越、绝对路径、Windows 盘符路径、反斜杠路径和符号链接。
- 限制 ZIP 文件数量、单文件解压大小和总解压大小，降低 ZIP bomb 风险。
- 安装包必须有 `release-manifest.json`，且内部文件 SHA-256 必须匹配。
- `update --apply` 必须提供调用方通过可信渠道获得的 ZIP SHA-256。
- 已有但未纳入旧 lock 的文件不被覆盖。
- 已纳入 lock 的文件若发生本地修改则拒绝升级。
- 仅删除旧 lock 管理且未被修改的过时文件。
- 项目自有 Skill 不属于共享工具管理范围。
- lock 记录 Manifest、Profile、Workflow 和已启用 Adapter 的输入哈希；修改内容但忘记增加版本号也会被 `check` 发现。
- 多文件更新前写入事务日志，异常时恢复；下次 `update --apply` 在项目锁保护下先恢复未完成事务。
- 使用 `.agent-spec/.sync.lock` 防止两个同步进程同时写入同一项目。
- `lock.json` 最后写入，避免锁文件提前声明尚未完成的状态。

## 命令

```sh
python tools/agent_spec.py init --project PATH [--apply]
python tools/agent_spec.py package [--source PATH] [--output PATH]
python tools/agent_spec.py check --project PATH
python tools/agent_spec.py diff --project PATH --bundle ZIP [--sha256 HASH]
python tools/agent_spec.py update --project PATH --bundle ZIP --sha256 HASH [--apply]
python tools/agent_spec.py render --project PATH --bundle ZIP [--sha256 HASH] [--output PATH]
python tools/agent_spec.py verify --project PATH
```

## 有意保留的限制

- ZIP 通过本地路径提供；网络下载和数字签名验证不在本原型范围内。
- SHA-256 用于完整性和版本锁定；分发者身份信任由调用者通过可信渠道确认。
- `render` 只生成预览，不单独改写已安装 AGENTS.md；修改 Profile 后应通过 `update --apply` 重新生成并更新 lock。
- 事务日志支持异常回滚和下次运行恢复，不承诺断电情况下整个文件树具有文件系统级原子性。
- 进程异常终止可能留下 `.sync.lock`；确认没有同步进程运行后，需人工删除遗留锁文件再重试。
- 当前没有针对所有操作系统和网络文件系统的并发锁保证；项目工作树应位于支持本地原子文件创建/替换的文件系统。
