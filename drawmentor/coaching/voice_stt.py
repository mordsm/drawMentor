from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

from drawmentor.config import get_settings


@dataclass
class TranscriptionResult:
    status: str  # "success" | "unavailable" | "provider_failed"
    transcript: str
    backend: str
    language: str
    latency_ms: float
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "transcript": self.transcript,
            "backend": self.backend,
            "language": self.language,
            "latency_ms": self.latency_ms,
            "error": self.error,
        }


async def transcribe_audio_bytes(
    *,
    audio_bytes: bytes,
    filename: str = "voice.webm",
    mime_type: str = "audio/webm",
    language: str = "he",
) -> TranscriptionResult:
    """Server-side STT fallback for Level 3 when browser Web Speech API is unavailable."""
    t0 = time.perf_counter()
    settings = get_settings()
    if not audio_bytes:
        return TranscriptionResult(
            status="unavailable",
            transcript="",
            backend="none",
            language=language,
            latency_ms=0.0,
            error="empty_audio",
        )

    backend = settings.stt_backend.strip().lower()
    if backend == "disabled":
        return TranscriptionResult(
            status="unavailable",
            transcript="",
            backend="disabled",
            language=language,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
            error="server_stt_disabled",
        )

    if backend in ("auto", "openai") and settings.openai_api_key and settings.model_provider.lower() == "openai":
        try:
            async with httpx.AsyncClient(timeout=45, verify=settings.effective_tls_verify) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    data={"model": settings.openai_stt_model, "language": language},
                    files={"file": (filename, audio_bytes, mime_type)},
                )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            if resp.status_code >= 400:
                return TranscriptionResult(
                    status="provider_failed",
                    transcript="",
                    backend="openai",
                    language=language,
                    latency_ms=latency_ms,
                    error=f"OpenAI STT error {resp.status_code}: {resp.text[:240]}",
                )
            text = str(resp.json().get("text", "")).strip()
            return TranscriptionResult(
                status="success",
                transcript=text,
                backend="openai",
                language=language,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            return TranscriptionResult(
                status="provider_failed",
                transcript="",
                backend="openai",
                language=language,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
                error=str(exc),
            )

    return TranscriptionResult(
        status="unavailable",
        transcript="",
        backend=backend,
        language=language,
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
        error=(
            "Server-side STT requires MODEL_PROVIDER=openai with OPENAI_API_KEY "
            "(browser Web Speech API or text input remains available)."
        ),
    )
