"""
LLM service — provider abstraction layer.

Single entry point for all LLM calls in the application.
"""

import os
import logging
import sys

logger = logging.getLogger(__name__)

_PROVIDER_GEMINI = "gemini"
_DEFAULT_PROVIDER = _PROVIDER_GEMINI


def generate_llm_response(
    user_prompt: str,
    system_prompt: str = "You are a senior software architect analyzing GitHub repositories.",
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> str:
    """
    Route an LLM request to the configured provider.

    Raises:
        RuntimeError: If the provider call fails.
    """
    provider = (os.getenv("PROVIDER") or _DEFAULT_PROVIDER).lower().strip()
    if provider != _PROVIDER_GEMINI:
        logger.warning("Provider '%s' is unsupported; routing to Gemini.", provider)

    logger.info("LLM request routed to Gemini provider.")
    from ai.providers.gemini_provider import generate_response
    return generate_response(user_prompt, system_prompt, max_tokens, temperature)


def run_gemini_validation() -> bool:
    """
    Validate GEMINI_API_KEY on startup without crashing the server if missing or unreachable.
    """
    print("\n" + "=" * 50)
    print(" GITINTEL STARTUP VALIDATION: GEMINI LLM PROVIDER")
    print("=" * 50)
    sys.stdout.flush()

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("[WARNING] GEMINI_API_KEY is missing in the environment or .env file.")
        print("[WARNING] Non-AI analytics endpoints will run, but AI analysis features will fail.")
        print("=" * 50 + "\n")
        sys.stdout.flush()
        return False

    import google.generativeai as genai
    from google.api_core.exceptions import PermissionDenied, Unauthenticated

    try:
        genai.configure(api_key=api_key)
        next(iter(genai.list_models(page_size=1, request_options={"timeout": 10.0})), None)
        default_model = (os.getenv("MODEL_NAME") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

        print("[SUCCESS] GEMINI_API_KEY loaded successfully!")
        print(f"[SUCCESS] Gemini connection verified. Default Model: {default_model}")
        print("=" * 50 + "\n")
        sys.stdout.flush()
        return True
    except (PermissionDenied, Unauthenticated) as e:
        print("[ERROR] GEMINI_API_KEY is loaded but is INVALID (Authentication Failure).")
        print(f"[ERROR] Gemini API Error: {e}")
        print("=" * 50 + "\n")
        sys.stdout.flush()
        return False
    except Exception as e:
        print("[WARNING] GEMINI_API_KEY is set, but startup verification could not reach Gemini API.")
        print(f"[WARNING] Gemini Check Error: {e}")
        print("=" * 50 + "\n")
        sys.stdout.flush()
        return False


