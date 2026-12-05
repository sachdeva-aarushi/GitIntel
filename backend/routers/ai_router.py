"""
AI analysis router.

Uses sync def so FastAPI executes blocking GitHub/Gemini calls in its threadpool
without starving the event loop.
"""

import json
from fastapi import APIRouter, HTTPException
from models.ai_model import (
    AIQuestionRequest,
    AIQuestionResponse,
    AISummaryRequest,
    AISummaryResponse,
)
from utils.cache import global_cache

router = APIRouter(tags=["AI Analysis"])


@router.post("/summary", response_model=AISummaryResponse)
def get_ai_summary(request: AISummaryRequest):
    """Generate an AI-narrated summary of repository health and analysis."""
    from ai.services.repo_ai_analysis import analyze_repository_ai

    cache_key = f"endpoint:ai_summary:{request.owner.lower()}:{request.repo.lower()}"

    def fetch():
        try:
            return analyze_repository_ai(request.owner, request.repo)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except RuntimeError as e:
            raise HTTPException(status_code=502, detail=str(e))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"AI analysis failed unexpectedly: {type(e).__name__}",
            )

    res = global_cache.get_or_fetch(cache_key, fetch)
    return AISummaryResponse(**res)


@router.post("/question", response_model=AIQuestionResponse)
def get_ai_question(request: AIQuestionRequest):
    """Answer a user question about a repository using its metrics."""
    from ai.services.repo_ai_analysis import ask_repository_question_ai

    def run_query():
        try:
            return ask_repository_question_ai(
                request.owner,
                request.repo,
                request.question,
                dashboard_context=request.dashboard_context,
                session_id=request.session_id,
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except RuntimeError as e:
            raise HTTPException(status_code=502, detail=str(e))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"AI Q&A failed unexpectedly: {type(e).__name__}",
            )

    # Multi-turn sessions depend on dynamic conversation history, so only cache stateless calls
    if request.session_id:
        res = run_query()
    else:
        ctx_key = json.dumps(request.dashboard_context or {}, sort_keys=True, default=str)
        cache_key = (
            f"endpoint:ai_question:{request.owner.lower()}:{request.repo.lower()}:"
            f"{request.question.lower().strip()}:{ctx_key}"
        )
        res = global_cache.get_or_fetch(cache_key, run_query)

    return AIQuestionResponse(**res)


