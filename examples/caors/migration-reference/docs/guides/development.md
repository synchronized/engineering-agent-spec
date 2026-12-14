<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 CAORS contributors -->

# 开发规范

本文档说明 CAORS 的目录结构、代码风格、格式化、静态检查和新增模块规则。

Agent 的全局行为、自主权和任务边界见仓库根目录 [AGENTS.md](../../AGENTS.md)。
文档的职责、目录、事实来源、计划收尾及验收记录规则见[项目文档规范](../../DOCUMENTATION_GUIDE.md)。

## 游戏底座的设计取舍

- 从具体调用方出发。新增公共类型、策略或扩展点时，说明哪个游戏运行时或工具场景需要它，现有接口在哪一步表达不了需求。标准库类型、已有能力或模块内函数能够完整表达契约时，优先复用。
- 按数据和代码的所有者划分职责。CAORS 提供可独立使用的值、反射、序列化和执行机制。资源加载、World/ECS、Prefab 合并、编辑器交互和文件提交由宿主组合。比如，读取资产引用只还原持久身份，何时加载资产由宿主决定。
- 先定义可观察的行为，再选择实现。公共入口说明谁拥有结果、借用何时失效、哪些输入会失败，以及失败后目标可能发生的变化。格式、线程模型或分配器的内部优化都应遵守这些契约。
- 用实际负载决定性能取舍。配置读取关注可诊断性，批量资源或存档读写关注临时分配、峰值内存和尾延迟。出现两种有实质成本差异的方案时，用同一份代表性数据比较；有益于一种负载的快路径可以留在后端。
- Alpha 重构允许替换公共接口。源码兼容和已写出的数据分开评估，用真实格式样本确定要迁移的语义。设计给出的候选签名按实现和调用方校正，版本承诺的调整在活动计划和版本范围中明确记录。

以上取舍依据[架构设计中的基础需求和模块边界](../plans/foundation/architecture.md)。

## 目录结构

```text
.
├── vendor/                 # 第三方目标入口与忽略的只读源码缓存
├── cmake/                  # 项目 CMake 工具函数
├── docs/                   # 按职责分类的文档
├── examples/               # 可运行示例
├── include/caors/          # 公共头文件和版本头模板
├── src/                    # 库目标和实现
│   └── caors/
├── tests/                  # 测试入口
├── CMakeLists.txt
├── CMakePresets.json
└── README.md
```

## 代码规范

- 使用 C++20，不引入低于项目标准的兼容写法。
- 自有普通头文件使用 `#pragma once`，放在文件顶部的版权声明之后。
- 采用偏 STL / RTTR 的库风格：公共 API 使用小写下划线命名，例如 `get_version()`。
- 仅在单个 `.cpp` 文件内部使用的自由函数、变量和辅助类型应放入匿名 namespace，避免暴露翻译单元外符号。
- CMake 使用 target-based 写法，优先使用 `target_sources`、`target_include_directories`、`target_link_libraries` 和 `target_compile_features`。
- 公共头文件模板放在 `include/caors/`，生成头文件放在构建目录下。
- 跨库边界的公共类和非内联函数使用 `CAORS_API` 标记。
- 库实现放在 `src/caors/`。
- 版本号由 [caors_version.cmake](../../cmake/caors_version.cmake) 的 `CAORS_PROJECT_VERSION` 唯一维护，根 `project()` 读取并派生版本组件。
- 新增模块时同步补充测试目录。
- 第三方源码不默认启用项目级 `-Werror`，避免外部警告影响本项目构建。

## CMake 命名

项目私有模块统一使用 `caors_*.cmake`，辅助函数统一使用 `caors_` 前缀，避免嵌入父工程时覆盖通用名称。
CMake 约定的 `CMakeLists.txt`、`caorsConfig.cmake.in` 和生成的包文件名保持标准格式。
模块职责见 [CMake 目录说明](../../cmake/README.md)。

## API 稳定性

当前阶段与兼容政策见[API 稳定性](../reference/api-stability.md)，Beta 验收见
[执行清单](../checklists/beta-readiness.md)。本页只维护开发与公开 API 设计规则。

## 公开 API 边界

- 对外可访问的函数参数、返回值、公开数据成员和公开继承关系不暴露 `detail` 命名空间类型。
- `detail` 类型可以出现在公开头文件的私有成员、friend 声明、模板实现细节或模块内部转发函数中，但不应成为用户正常调用路径的一部分。
- 如果某个 `detail` 类型需要被用户查询，应优先增加只读 view、builder、traits 或 ops 公开包装，而不是直接移动内部结构。
- 公共测试、示例和文档应优先使用公开 API；只有专门验证内部实现边界的测试才允许包含 `detail` 头。
- 新增模块时优先让公开类型位于对应主题命名空间，例如 `caors::meta`、`caors::objects`；根命名空间只保留高频、跨模块、语义稳定的便捷别名。
- 不把低层策略对象、临时结果、请求状态、配置条目、注册 helper、`*_ops`、`*_fn` 或 source/provider/loader 这类组合件放入根命名空间。新增根别名前应确认它比模块命名空间更清晰，并且不会扩大普通用户的 API 表面噪声。
- 当前允许保留在根命名空间的典型类别包括：基础错误和值结果类型、核心容器和字符串、GUID / type_id 这类基础身份、内存资源基础 API、`meta::any` / `any_ref` / `variant` 这类跨模块值类型和对象的高频语义别名。序列化格式操作位于 `caors::serialization::json` 和 `caors::serialization::messagepack`。
- events、tasks、platform 的公开 API 默认只放在对应模块命名空间；对象模块只把高频身份、引用和 handle 类型放入根命名空间，manager、index、resolver、source、provider、loader、request 等组合件不放根命名空间。
- 不保留阻碍模块边界收敛的旧兼容转发头。meta value 相关代码统一使用 `caors/meta/value*.h` 与 `caors::meta::*`。
- 类型擦除函数表使用 `*_ops` 命名，通常属于内部或高级实现；用户可见的类型能力应优先提供 `*_capability` facade，实例访问优先返回绑定后的 `*_view`。
- 公开 capability facade 不直接暴露 `void*`。构造未知类型值时优先返回 `meta::any`，引用已有对象时优先返回 `meta::any_ref` 或绑定后的 view；裸 `void*` 只放在底层 `*_ops`、model 和 `detail` helper 中。
- 公共头应自包含并避免依赖偶然传递 include；只需要保存指针或引用时优先前置声明，把完整内部定义留在 `.cpp` 或内部头中。

### 基础模块的 include 依赖

修改基础层时，在已配置的测试构建目录运行：

```sh
ctest -C Release -R "caors[.]architecture" --output-on-failure
```

检查使用宿主 Python 3，扫描全部 16 个模块的公共头、私有头和实现文件，直接依赖遵循[模块依赖表](../plans/greenfield/architecture.md#4-依赖规则与完整白名单)。

Integration 按[九个适配器各自的规则](../plans/greenfield/integration.md)检查，同模块内跨适配器的引用也要显式允许。新增适配器文件须登记对应规则。其中 GUID v4 的实现可引用平台取熵接口，Core 的 `owned_object.h` 可引用 Identity 的 `type_id.h`。

也可在仓库根目录单独运行：

```sh
python tests/architecture/check_includes.py
```

检查读取各平台条件分支里的字面量 include，按文件位置解析相对路径，并展开共用转发头。诊断列出文件、行号与违规方向。宏生成的 include、前置声明和链接符号仍靠编译测试与评审核对。组件是否值得新增，以实际调用方所需的编译条件和安装消费用例为据。

## 代码格式与静态检查

项目提供以下配置文件：

- `.clang-format`：基于 LLVM 风格微调，整体偏 STL / RTTR 这类库代码排版。
- `.clang-tidy`：启用 bugprone、performance、portability、modernize 和 readability 相关检查，并排除部分噪声较大的规则。

格式化单个文件：

```sh
clang-format -i src/caors/version.cpp
```

检查单个源文件：

```sh
clang-tidy src/caors/version.cpp -p build
```

`clang-tidy` 依赖 `compile_commands.json`，当前 preset 已开启 `CMAKE_EXPORT_COMPILE_COMMANDS`。第三方源码缓存 `vendor/cache/` 不作为项目代码检查目标。

`include/caors/version.h.in` 包含 CMake 占位符，不直接使用 `clang-format` 格式化；需要检查时以生成后的 `version.h` 为准。

## 工作树

从主检出根目录创建附加工作树，统一放在 `.worktrees/<主题>`。同一任务复用已有工作树。从附加工作树内开始新任务时，先回到主检出根目录，避免嵌套。

```sh
git fetch origin
git worktree add -b feature/example .worktrees/example origin/main
git worktree list
```

验收后确认改动已提交、需要保留的本地产物已归档，再从主检出执行：

```sh
git worktree remove .worktrees/example
```

若检出的是固定提交，先确认分支、标签或归档引用能找回它。移除工作树会释放检出目录，分支和提交可继续使用。

## 开发到发布

### 单人功能开发

`main` 是唯一长期主线。开始一个新功能时，从最新 `origin/main` 创建 `feature/<主题>`。需求尚在讨论时就可以开分支，也可以用草稿 PR 讨论第一笔计划提交。在飞书或 PR 里拍板后，把影响实现的决定和验收条件写回该分支的计划。小修复可以直接在 PR 描述中说明预期行为。

同一功能沿用同一分支和 PR。开发中需求有变，在原计划中说明改了什么、为什么改，并同步调整实现和测试。如果变动影响整版交付范围，再更新对应版本页。

| 正在做的事 | 分支与工作树的选择 |
| --- | --- |
| 临时修一个独立的 bug | 保留当前工作树及其未提交修改。从最新 `origin/main` 给修复建另一个工作树，修复 PR 指向 `main`。 |
| 想在当前实现上试另一种方案 | 把实验需要的改动先提交到当前 feature，再从这个提交派生实验分支。需要同时保留两个现场时，给实验另建工作树。采纳的实验合回原 feature。 |
| 多个模块必须配套切换 | 用当前 feature 临时集成。需要并行时从它派生子分支，子 PR 合回它。汇总 PR 指向 `main`，写明独立可用的验收条件。 |
| 同一版本内还有其他可独立交付的功能 | 各自从最新 `origin/main` 开始。通过相应评审和验证即可合入 `main`，由版本页归集本版范围。 |

例如，已有 `feature/example` 时，可在主检出根目录执行：

```sh
git worktree add -b feature/example-alt .worktrees/example-alt feature/example
```

实验工作树从原功能最近一次提交开始。

### 分支类型与验收

| 分支 | 职责 |
| --- | --- |
| `feature/<topic>` | 新功能或完整重构 |
| `fix/<topic>` | 缺陷和可移植性修复 |
| `docs/<topic>` | 文档内容与架构 |
| `chore/<topic>` | 构建、CI 和仓库维护 |
| `release/X.Y.Z` | 从最新 main 创建，只收口版本元数据、范围、变更与验收 |

执行顺序：

1. 检查工作区、当前分支与相关计划，按任务依赖选择起点和 PR 目标。
2. 明确目标、非目标与验证范围，实施最小相关改动，同步公开注释、参考、测试和示例。
3. 子阶段完成且相关验证通过后创建聚焦提交；不为每个机械步骤建立长期分支或 PR。
4. 达到可评审状态后，将已有草稿 PR 转为待评审，或推送当前分支并创建 PR。
5. 按[CI 策略](ci.md)选择验证，记录被验证 SHA、结果与未验证项；失败修复继续更新同一 PR。
6. 检查提交范围、`git diff --check`、用户可见变更与迁移说明；在授权及仓库规则范围内完成合并，不绕过失败检查，合并后结束短期分支。

版本开发分支应能直接查到已确认的版本范围、实施计划和验收入口。版本范围维护在 `docs/versions/`，链接到 `docs/plans/` 的实施计划，验证结果归入 `docs/records/`。若计划先在独立 PR 起草，应及时合入承接实现的分支；若已进入 main，则将该提交同步到开发分支。范围或验收条件变化时，同步更新对应文档。

### 核对 PR 去向

Agent 可以使用仓库的 [`caors-dev-flow` Skill](../../.agents/skills/caors-dev-flow/SKILL.md)。也可以从仓库目录用 Python 3 和已登录的 GitHub CLI 直接查询：

```sh
python scripts/pr_flow.py --base main --integration feature/v0.10-foundation
```

报告列出各分支的提交快照，以及每个开放 PR 的 HEAD 是否在这些提交的历史中。省略 `--integration` 可只检查目标分支。压缩合并或变基后，需结合原 PR 的合并记录核对内容；批准情况单独查看评审记录。

已知将进入发布的用户可见变更写入[CHANGELOG](../../CHANGELOG.md)的 Unreleased；版本范围由[版本文档](../versions/README.md)组合关联 Plan，开发阶段不提前创建发布标签。

### 版本准备与发布的边界

功能和缺陷先经 PR 合入 main，不直接进入 release 分支。

版本准备 PR 收口工程版本、CHANGELOG、固定范围与候选验收，合入 main 后固定最终发布 SHA。正式发布只读取该提交，执行干净验证、制品检查、tag/Release 和公开下载复核。

详细步骤统一由[发布流程](release.md)维护，检查条件由[发布清单](../checklists/release-readiness.md)维护。

发布任务必须明确目标版本和交付范围；整理流程文档本身不代表执行一次发布。分支保护、required checks 和发布权限由仓库设置控制，本规范不声称已经自动启用这些设置。

## 测试目录规则

测试发现、目标命名、文件拆分、辅助头和特殊 CMake 入口统一见[测试组织规范](../../tests/README.md)。

## 新增模块

新增主题模块时建议同步处理：

- 公共 API 放入 `include/caors/` 或对应主题子目录。
- 实现放入 `src/caors/`。
- 行为测试放入 `tests/<topic>/<leaf-topic>/`，遵循“叶子目录生成测试可执行文件”的规则。
- 示例放入 `examples/<topic>/`，规则见 [examples/README.md](../../examples/README.md)。
- 优先扩展对应专题文档 `docs/reference/<topic>.md`；需要独立教程、指南或概念时按文档规范选择落点，并在[文档中心](../README.md)对应分类或其链接的分类索引中挂入口。
