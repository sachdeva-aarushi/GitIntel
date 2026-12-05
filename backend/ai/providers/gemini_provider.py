"""
Gemini LLM provider.

Wraps the official Google Generative AI SDK for Gemini models.
Contains ONLY provider-level concerns:
- client initialization
- API call execution
- provider-specific error handling and timeouts
"""

import os
import logging
import google.generativeai as genai
from google.api_core.exceptions import (
    DeadlineExceeded,
    GoogleAPICallError,
    InvalidArgument,
    NotFound,
    PermissionDenied,
    ResourceExhausted,
    Unauthenticated,
)

logger = logging.getLogger(__name__)

_configured_api_key: str | None = None


def _configure_client() -> None:
    """Configure the Google Generative AI SDK using GEMINI_API_KEY."""
    global _configured_api_key
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise EnvironmentError(
            "GEMINI_API_KEY is not set. "
            "Add it to your .env file or environment variables: GEMINI_API_KEY=your_key_here"
        )
    if _configured_api_key != api_key:
        genai.configure(api_key=api_key)
        _configured_api_key = api_key


def _extract_response_text(response) -> str:
    """Safely extract generated text from a Gemini SDK response."""
    try:
        text = response.text
    except ValueError as exc:
        candidates = getattr(response, "candidates", None) or []
        finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
        raise RuntimeError(
            f"Gemini did not return text output (finish_reason={finish_reason})."
        ) from exc

    if not text or not text.strip():
        raise RuntimeError("Gemini returned an empty response.")
    return text


def generate_response(
    user_prompt: str,
    system_prompt: str = "You are a senior software architect analyzing GitHub repositories.",
    max_tokens: int = 2048,
    temperature: float = 0.3,
) -> str:
    """
    Generate a response from the Gemini LLM.

    Raises:
        RuntimeError: On missing credentials, timeout, rate limit, or API failure.
    """
    model_name = (os.getenv("MODEL_NAME") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    try:
        _configure_client()

        model = genai.GenerativeModel(
            model_name=model_name,
            system_instruction=system_prompt,
        )
        generation_config = genai.types.GenerationConfig(
            max_output_tokens=max_tokens,
            temperature=temperature,
        )

        response = model.generate_content(
            user_prompt,
            generation_config=generation_config,
            request_options={"timeout": 30.0},
        )
        return _extract_response_text(response)

    except EnvironmentError as e:
        raise RuntimeError(str(e)) from e

    except (PermissionDenied, Unauthenticated) as e:
        logger.error("Gemini authentication failed — check GEMINI_API_KEY: %s", e)
        raise RuntimeError("LLM authentication failed. Check your GEMINI_API_KEY.") from e

    except ResourceExhausted as e:
        logger.warning("Gemini rate limit exceeded: %s", e)
        raise RuntimeError("LLM rate limit exceeded. Please try again shortly.") from e

    except DeadlineExceeded as e:
        logger.warning("Gemini request timed out: %s", e)
        raise RuntimeError("LLM request timed out. Please try again.") from e

    except (InvalidArgument, NotFound) as e:
        logger.error("Gemini invalid request or model '%s': %s", model_name, e)
        raise RuntimeError(f"LLM configuration error for model '{model_name}': {e}") from e

    except GoogleAPICallError as e:
        logger.error("Gemini API error: %s", e)
        raise RuntimeError(f"Gemini API error: {e.message if hasattr(e, 'message') else str(e)}") from e

    except RuntimeError:
        raise

    except Exception as e:
        logger.error("Unexpected error in Gemini provider: %s", e)
        raise RuntimeError(f"LLM provider error: {str(e)}") from e
