---
name: media-ai-pipeline
description: 修改音频提取、VAD、Whisper/ASR、字幕保存、转码和 MCP 媒体工具时使用，确保时间戳、产物隔离和任务生命周期正确。
---

# 媒体与 AI 链路

当前上传转写链路为：

```text
上传视频 → C++/FFmpeg 抽取音频 → 16kHz 单声道 PCM
→ Silero-VAD（不可用时 RMS fallback）→ Whisper/faster-whisper
→ MCP 任务结果 → C++ 保存字幕 → MySQL/Redis 结果复用
```

修改前阅读 `thirdParty/MCP/src/media/executor.cpp`、`inference/audio_frontend.py`、`inference/speech.py` 和 Agent 的 `_transcribe`。Silero-VAD 是预训练推理模型，不需要训练；使用 `AVPLAYER_REQUIRE_SILERO_VAD=1` 验证强制模型路径。上传文件没有麦克风回采，不能把 AEC/RNNoise 写成现有链路已完成。

任何耗时工具都必须通过 JobStore 领取，使用 `execution_version` 目录隔离产物。成功结果才可写入 `result_json` 和业务结果；取消、租约丢失、旧 Worker 恢复时必须禁止回写。

验证至少包含 Python 语法检查、音频前处理样例、MCP 租约测试和一次真实 `transcribe_subtitle` 任务。没有 Whisper 权重或模型服务时，明确记录为环境阻塞，不修改代码绕过检查。
