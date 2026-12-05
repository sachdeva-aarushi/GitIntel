"""Token estimation and context budget truncation utilities."""

# Cap context size to keep Gemini API latency predictable (~4 chars per token).
MAX_CONTEXT_TOKENS = 6000


def estimate_tokens(text: str) -> int:
    """Estimate token count using the ~4 characters/token heuristic."""
    return max(1, len(text) // 4)


def truncate_to_token_budget(text: str, max_tokens: int = MAX_CONTEXT_TOKENS) -> str:
    """Truncate text to fit within the token budget."""
    max_chars = max_tokens * 4
    if len(text) <= max_chars:
        return text

    truncated = text[:max_chars]
    return truncated + "\n\n[Context truncated to fit model token limit.]"


def fits_in_budget(text: str, max_tokens: int = MAX_CONTEXT_TOKENS) -> bool:
    """Return True if the text fits within the token budget."""
    return estimate_tokens(text) <= max_tokens
