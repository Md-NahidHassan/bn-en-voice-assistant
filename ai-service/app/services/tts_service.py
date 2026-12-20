from typing import AsyncIterator

import edge_tts


class TTSGenerationError(RuntimeError):
    """Raised when Edge TTS fails to produce audio."""


async def generate_tts_stream(text: str, voice_id: str) -> AsyncIterator[bytes]:
    """
    Generate an MP3 audio byte stream using edge-tts.
    Eagerly pulls the first audio chunk before returning the async generator
    so upstream errors surface cleanly prior to sending HTTP 200 headers.
    """
    communicate = edge_tts.Communicate(text=text, voice=voice_id)
    stream = communicate.stream()

    first_chunk: bytes | None = None
    try:
        async for chunk in stream:
            if chunk.get("type") == "audio" and chunk.get("data"):
                first_chunk = chunk["data"]
                break
    except Exception as exc:
        raise TTSGenerationError(f"Failed to synthesize speech via Edge TTS: {exc}") from exc

    if not first_chunk:
        raise TTSGenerationError("No audio data was returned for the supplied text and voice.")

    async def _chunk_iterator() -> AsyncIterator[bytes]:
        yield first_chunk
        async for chunk in stream:
            if chunk.get("type") == "audio" and chunk.get("data"):
                yield chunk["data"]

    return _chunk_iterator()
