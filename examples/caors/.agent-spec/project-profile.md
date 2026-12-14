## CAORS 项目上下文

CAORS 是 C++20 游戏引擎基础设施库，采用 CMake、STL/RTTR 风格小写下划线 API。提供底层机制，宿主负责资源、资产、IO、World/ECS 和应用策略。架构候选不代表当前实现；通过源码、测试及 docs/README.md 导航核实。中文沟通、注释和自有文档，UTF-8/LF，保留 SPDX/MIT 和版权头；公共头中文 Doxygen，RAII，翻译单元私有辅助符号使用匿名 namespace。遵循 .clang-format、公共 API 与模块边界规则。专业入口：docs/guides/development.md、cmake/README.md、DOCUMENTATION_GUIDE.md。使用 target-based CMake，维护测试目标与已有 presets；新增 API 或修复优先补充测试。
