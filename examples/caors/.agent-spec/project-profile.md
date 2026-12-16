<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 CAORS contributors -->

## CAORS 项目概览

CAORS 是面向游戏引擎、实时应用和数据驱动工具的 C++20 基础设施库。使用 CMake 3.23 及以上版本，
通过 `CMakePresets.json` 选择工具链。Windows、Linux 和 Emscripten 的验证范围见 `docs/engineering/ci.md`。

## 模块与接口边界

- 从 `include/caors/` 的公共头、`src/caors/` 的实现和 `tests/` 的行为测试核实接口。
  组件依赖与导出以 `src/CMakeLists.txt` 为准。区分 CMake 组件与实际二进制库。
- memory 支持 containers，identity 与 containers 支撑 core。data 和 meta 提供数据与类型元信息。
  序列化区分 schema、format 和 native，涉及原生类型时检查 meta 依赖。
- execution 依赖 core 和 platform，async 与 jobs 分别基于 execution。跨组件连接先查 integration 目录和
  对应组合目标，例如 events_async 与 async_jobs。数学组件的 GLM 依赖单独导出。
- 交换 CAORS 对象的宿主、插件与动态库必须共享同一个 CAORS runtime 实例。私有静态实例的对象、
  allocator 和 runtime 身份不得跨模块传播。改动前核对 `docs/concepts/module-boundary.md` 与
  `docs/reference/api-stability.md`，并检查使用方的生命周期和兼容性。
