# AVPlayer 项目协作规范

## Project Overview

AVPlayer 是以 C++ 服务端为核心的音视频与 AI 平台。统一 `avplayer_server` 提供 HTTP/WebSocket 网关、gRPC 数据与媒体接口、FFmpeg/WebRTC 播放和 MySQL/Redis 数据访问；Python Agent 负责模型调用与流程编排；仓库内的 C++ MCP 负责媒体工具和耗时任务执行；Web 与 Qt 是客户端。

主要运行链路：Web → C++ HTTP/WebSocket 网关 → Python Agent/MCP 或媒体会话；耗时任务通过 RabbitMQ 分发，状态与事件通过 MySQL/Kafka 持久化和统计。

## Repository Structure

- `services/server`：统一 C++ 服务端。网关、数据服务和媒体能力在同一进程，除非任务明确要求，不拆成新的运行进程。
- `services/media`、`libs/media-core`：媒体解码、同步、编码、WebRTC 和录制。不要在这里放 HTTP 路由、Agent 编排或数据库 SQL。
- `services/agent`：Python gRPC Agent、LangGraph、模型客户端和 MCP 调用。不要在 Python 中重复实现 C++ 媒体工具。
- `thirdParty/MCP`：仓库归属的普通源码，不是 Git 子模块。媒体执行器、任务租约、RabbitMQ/Kafka、MCP JSON-RPC 和共享 MySQL 代码位于这里。
- `apps/web`：浏览器客户端。WebRTC 信令经 WebSocket 进入 C++ 网关；媒体帧走 WebRTC。
- `proto`：跨组件 Protobuf/gRPC 契约。修改字段时保持编号兼容并检查 C++、Python 调用方。

更完整的目录说明见 `ARCHITECTURE.md`；各源码目录的入口说明见对应 `README.md`。

## Development Principles

### Architecture Constraints

- 网页上传直接使用 HTTP `POST /upload`，C++ 网关分块写入共享 `UploadTransaction`；不要为了网页上传增加 HTTP→本机 gRPC 转发。
- 原生客户端仍可使用 gRPC `UploadMedia`，但必须复用同一上传事务逻辑。
- WebRTC 信令链路保持：浏览器 WebSocket → C++ 网关 → gRPC/媒体会话；SDP/ICE 之外的音视频帧不经过 HTTP、WebSocket 或 gRPC。
- Agent 调用 MCP 时，单实例直接访问 Worker；多实例使用 ZooKeeper 注册、MCP Proxy 转发，Agent 的 `AVPLAYER_MCP_URL` 必须指向 Proxy。
- 耗时任务使用 RabbitMQ 分发、MySQL 任务状态与租约、Kafka 事件；不能重新引入进程内任务队列或 SQLite 运行时仓储。
- MySQL 事务必须覆盖状态变更和对应 outbox 写入；Worker 完成必须校验 owner、租约和 `execution_version`，旧执行者不得回写。
- 文件系统保存视频、音频、字幕和剪辑产物；MySQL 保存元数据、任务、结果、发件箱、审计和统计；Redis 只作为可重建缓存。
- 上传视频转写是离线文件链路。Silero-VAD/Whisper 可用于该链路；WebRTC AEC、RNNoise 只有在增加实时麦克风采集链路后才适用，不得在简历或文档中虚构已接入。

## Workflow

1. 先阅读相关目录的 `README.md`、根目录 `ARCHITECTURE.md`、`STARTUP.md` 和对应 CMake 文件。
2. 选择最小改动位置，优先复用已有接口和共享实现。不要同时保留两套实现。
3. 修改协议、持久化、租约、媒体格式或运行端口时，同步更新文档和测试。
4. 运行与改动相匹配的构建/测试；如果依赖、broker、模型或 Docker 不可用，记录实际阻塞点，不把未执行的验证写成通过。
5. 检查 `git diff --check`、未跟踪文件和路径引用，避免把模型、密钥、数据库文件、构建目录提交进仓库。

## Build & Test

- C++ 后端：`cmake --build cmake-build-debug --target avplayer_server playback_event_consumer -j4`
- MCP：`cmake --build build/mcp -j4`，并在 `AVPLAYER_MYSQL_DSN` 和 `AVPLAYER_PROJECT_ROOT` 已设置时运行 `ctest --test-dir build/mcp --output-on-failure`
- MCP 租约/重试：`build/mcp/mysql_lease_test`
- Web：`npm --prefix apps/web run build`
- 网关全链路：`tests/cpp_gateway_integration.py`
- Agent 独立链路：`tests/mcp_independent_agent.py`

先构建受影响的目标，再运行对应测试。涉及真实数据库、消息 broker、模型或多进程的测试，要在报告中注明运行条件；只完成静态检查不能算完整验证。

## Completion Criteria

任务完成前应满足：

1. 代码行为与任务目标一致，未留下重复实现、临时调试代码或未处理的错误路径。
2. 受影响的构建目标成功，相关测试通过；无法运行的验证项必须说明具体阻塞原因。
3. 协议、配置、目录职责或启动方式发生变化时，相关 README、`ARCHITECTURE.md`、`STARTUP.md` 和验证记录已同步。
4. 关键资源在失败、取消、断连和重启场景下有明确清理或恢复行为。
5. 最终报告包含修改文件、验证命令、实际结果和剩余限制。

## 文档要求

新模块要在所在目录补充 README，说明职责、入口、依赖和不负责的内容。所有启动命令以 `STARTUP.md` 为准；架构变化同步维护 `ARCHITECTURE.md` 和相关模块文档。简历或验证记录只能使用实际运行得到的指标。

## 工作目录和敏感文件

`storage/`、`cache/`、`resource/` 模型、`config/secret_key.yaml`、`.venv/`、`.tools/`、`build/` 和 `cmake-build-debug/` 是本地运行内容。除非用户明确要求迁移或诊断，不删除用户数据、不清空 MySQL、Redis、RabbitMQ 或 Kafka 数据。
