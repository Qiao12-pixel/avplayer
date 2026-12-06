"""Offline audio front-end for the speech worker.

The uploaded-video path is file based, so microphone-only AEC is intentionally
not applied here.  This module keeps timestamps stable, performs 16 kHz mono
PCM normalization, and gates low-energy frames before Whisper inference.
Silero VAD is used when installed; the deterministic RMS gate is the fallback.
"""
from __future__ import annotations

import audioop
import json
import struct
import subprocess
import wave
from pathlib import Path


def _silero_gate(raw: bytes, rate: int, width: int) -> tuple[bytes, int]:
    """Run the pretrained Silero model when silero-vad/torch are available."""
    if rate != 16000 or width != 2:
        raise RuntimeError("Silero-VAD requires 16-bit 16kHz PCM")
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad

    model_path = Path(__import__("os").environ.get("AVPLAYER_SILERO_VAD_MODEL", ""))
    try:
        model = load_silero_vad(onnx=False, model_path=str(model_path)) if model_path else load_silero_vad(onnx=False)
    except TypeError:
        # Older silero-vad releases expose only the packaged pretrained model.
        model = load_silero_vad(onnx=False)
    samples = torch.frombuffer(raw, dtype=torch.int16).clone().float() / 32768.0
    regions = get_speech_timestamps(samples, model, sampling_rate=rate,
                                    threshold=float(__import__("os").environ.get("AVPLAYER_VAD_THRESHOLD", "0.5")),
                                    min_speech_duration_ms=120,
                                    min_silence_duration_ms=120,
                                    speech_pad_ms=80)
    mask = bytearray(len(raw))
    for region in regions:
        start, end = int(region["start"]) * width, int(region["end"]) * width
        mask[start:min(end, len(raw))] = raw[start:min(end, len(raw))]
    frame_bytes = max(1, int(rate * 0.02) * width)
    return bytes(mask), sum(1 for offset in range(0, len(mask), frame_bytes)
                           if any(mask[offset:offset + frame_bytes]))


def _rms_gate(raw: bytes, rate: int, width: int) -> tuple[bytes, int]:
    frame_bytes = max(1, int(rate * 0.02) * width)
    voiced = 0
    output = bytearray()
    for offset in range(0, len(raw), frame_bytes):
        frame = raw[offset:offset + frame_bytes]
        if not frame:
            continue
        level = audioop.rms(frame, width)
        # Keep the original duration so Whisper timestamps remain valid.
        if level >= 350:
            voiced += 1
            output.extend(frame)
        else:
            output.extend(b"\0" * len(frame))
    return bytes(output), voiced


def preprocess(source: Path, target: Path) -> dict:
    """Convert audio to stable PCM and gate silence without shifting time."""
    target.parent.mkdir(parents=True, exist_ok=True)
    normalized = target.with_suffix(".normalized.wav")
    subprocess.run([
        "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(source),
        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(normalized)
    ], check=True)
    with wave.open(str(normalized), "rb") as audio:
        rate, channels, width, frames = audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()
        raw = audio.readframes(frames)
    vad_name = "silero-vad"
    try:
        gated, voiced_frames = _silero_gate(raw, rate, width)
    except Exception as error:
        import os
        if os.environ.get("AVPLAYER_REQUIRE_SILERO_VAD") == "1":
            raise RuntimeError("Silero-VAD model unavailable; install silero-vad/torch or set AVPLAYER_SILERO_VAD_MODEL") from error
        gated, voiced_frames = _rms_gate(raw, rate, width)
        vad_name = "rms-fallback:" + type(error).__name__
    with wave.open(str(target), "wb") as output:
        output.setnchannels(channels)
        output.setsampwidth(width)
        output.setframerate(rate)
        output.writeframes(gated)
    normalized.unlink(missing_ok=True)
    return {
        "sample_rate": rate,
        "channels": channels,
        "duration_ms": int(frames * 1000 / rate),
        "voiced_frames": voiced_frames,
        "vad": vad_name,
        "aec": "not-applicable-uploaded-file",
        "rnnoise": "not-enabled",
    }
