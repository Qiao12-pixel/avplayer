---
name: backend-build-validation
description: 构建和验证 AVPlayer 的 C++ 后端、MCP、Web 及跨进程链路时使用，尤其适用于构建目录重建、协议修改和启动故障排查。
---

# 后端构建与验证

先检查 `.tools/conan/bin/conan`、`cmake-build-debug`、`build/mcp`、本机 MySQL/Redis/RabbitMQ/Kafka 和项目配置。构建目录被删除时，先恢复 Conan 生成器，再配置 CMake；不要把 `conan` 已在 PATH 中当作前提。

主工程验证目标：

```sh
.tools/conan/bin/conan install . -of cmake-build-debug -s build_type=Debug -s compiler.cppstd=17 --build=missing
cmake -S . -B cmake-build-debug -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_PREFIX_PATH="$PWD/cmake-build-debug/build/Debug/generators;/opt/homebrew"
cmake --build cmake-build-debug --target avplayer_server playback_event_consumer -j4
```

MCP 验证目标：

```sh
.tools/conan/bin/conan install thirdParty/MCP -of build/mcp -s build_type=Debug --build=missing
cmake -S thirdParty/MCP -B build/mcp -DCMAKE_BUILD_TYPE=Debug -DMCP_ENABLE_AVPLAYER=ON
cmake --build build/mcp -j4
AVPLAYER_MYSQL_DSN='mysql://avplayer:avplayer@127.0.0.1:3306/avplayer' \
AVPLAYER_PROJECT_ROOT="$PWD" ctest --test-dir build/mcp --output-on-failure
```

遇到 libdatachannel 报错时检查 `cmake-build-debug/_deps/libdatachannel-src/deps/{plog,usrsctp,libsrtp,libjuice}` 是否有 `CMakeLists.txt`。半初始化的 Git 子模块需要递归强制更新；不要把“配置生成”误报为“构建完成”。

跨进程测试必须记录实际 broker、数据库和端口。`ctest` 如果没有 `AVPLAYER_MYSQL_DSN` 或 `AVPLAYER_PROJECT_ROOT`，失败可能只是运行条件缺失，应补齐同一运行环境后重跑。
