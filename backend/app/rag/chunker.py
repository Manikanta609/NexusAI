from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentChunk:
    """A single chunk of extracted document text with its sequential index."""

    index: int
    text: str


def _find_split_point(text: str, start: int, target_end: int) -> int:
    """Prefer splitting near a paragraph, newline, or space boundary."""
    window = text[start:target_end]
    for delimiter in ("\n\n", "\n", ". ", " "):
        pos = window.rfind(delimiter)
        if pos > len(window) // 2:
            return start + pos + len(delimiter)
    return target_end


def chunk_text(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> list[DocumentChunk]:
    """Split text into overlapping chunks suitable for embedding and retrieval."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

    cleaned = "\n".join(line.rstrip() for line in text.strip().splitlines()).strip()
    if not cleaned:
        return []

    chunks: list[DocumentChunk] = []
    start = 0
    total_len = len(cleaned)
    idx = 0

    while start < total_len:
        target_end = min(start + chunk_size, total_len)
        end = (
            target_end if target_end == total_len else _find_split_point(cleaned, start, target_end)
        )

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(DocumentChunk(index=idx, text=piece))
            idx += 1

        if end >= total_len:
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks
