"""Whisper through OpenVINO GenAI on one device."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import openvino_genai

from .text import clean


class Transcriber:
    def __init__(self, model: Path, device: str, cache_dir: Path):
        cache_dir.mkdir(parents=True, exist_ok=True)
        # CACHE_DIR keeps the compiled blob: the NPU's first compile takes
        # ~10 s, later loads under 1 s.
        self._pipeline = openvino_genai.WhisperPipeline(str(model), device, CACHE_DIR=str(cache_dir))
        self._config = self._pipeline.get_generation_config()
        self._config.language = "<|en|>"
        self._config.task = "transcribe"
        self.device = device

    def __call__(self, audio: np.ndarray) -> str:
        return clean(self._pipeline.generate(audio.tolist(), self._config).texts[0])
