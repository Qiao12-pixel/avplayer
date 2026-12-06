---
name: project-documentation
description: 为 AVPlayer 新模块补 README、启动说明、架构说明、验证记录或简历技术描述时使用。
---

# 项目文档

目录 README 只描述该目录的职责、入口、依赖关系和边界；不要复制整份根架构文档。架构变化同步更新 `ARCHITECTURE.md`，可执行命令同步更新 `STARTUP.md`，验证数字写入对应 `VALIDATION_*.md`。

技术描述必须区分：实际运行的代码、可选能力、预留接口和未验证的部署方式。不要把 Docker 未成功启动写成已验证，不要把 RMS fallback 写成 Silero 已运行，不要把 AEC/RNNoise 写成已集成的实时链路。

代码位置引用使用仓库相对路径和关键符号；启动文档优先给出当前本机可执行命令，并说明所需端口、环境变量和停止方式。简历指标必须来自实际测试输出，并注明测试环境和测量口径。
