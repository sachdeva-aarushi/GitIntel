import os
import time
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from ai.services.llm_service import generate_llm_response, run_gemini_validation
from analysis.commit_analysis import analyze_commits
from analysis.contributor_analysis import analyze_contributors
from routers import risk_router
from routers.ai_router import router as ai_router
from routers.commits_router import router as commits_router
from routers.health_router import router as health_router
from routers.overview_router import router as overview_router
from routers.structure_router import router as structure_router
from services.github_service import (
    get_commits,
    get_contributors,
    get_rate_limit,
    run_startup_validation,
)
from utils.cache import global_cache


def _get_cors_origins() -> list[str]:
    raw = (os.getenv("CORS_ORIGINS") or "*").strip()
    if not raw or raw == "*":
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    run_startup_validation()
    run_gemini_validation()
    yield


app = FastAPI(
    title="GitHub Repo Health Analyzer API",
    description="Analyzes commit activity and health metrics for public GitHub repositories.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(overview_router)
app.include_router(structure_router)
app.include_router(commits_router)
app.include_router(health_router)
app.include_router(risk_router.router)
app.include_router(ai_router, prefix="/ai", tags=["AI Analysis"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    """Root endpoint to check if API is running."""
    return {"status": "API running", "version": "1.0.0"}


@app.get("/health")
def health():
    """Health check reporting API status, credential presence, and GitHub rate-limit info."""
    rate = get_rate_limit()
    token_set = bool((os.getenv("GITHUB_TOKEN") or "").strip())
    gemini_set = bool((os.getenv("GEMINI_API_KEY") or "").strip())
    return {
        "status": "healthy",
        "github_token_configured": token_set,
        "gemini_api_key_configured": gemini_set,
        "llm_provider": (os.getenv("PROVIDER") or "gemini").strip() or "gemini",
        "rate_limit": rate,
    }


@app.get("/test/{owner}/{repo}")
def test_repo(owner: str, repo: str):
    """Fetch a repository's recent commits and return the count."""
    commits = get_commits(owner, repo)
    if commits is None:
        raise HTTPException(
            status_code=404,
            detail=f"Could not fetch data for repository {owner}/{repo}. "
            "Please check if the repository exists and you are not rate-limited.",
        )

    return {
        "repository": f"{owner}/{repo}",
        "commit_count": len(commits),
    }


@app.get("/commits/{owner}/{repo}")
def get_commit_analysis(owner: str, repo: str):
    cache_key = f"endpoint:commits:{owner.lower()}:{repo.lower()}"

    def fetch():
        commits = get_commits(owner, repo)
        if commits is None:
            raise HTTPException(
                status_code=404,
                detail=f"Could not fetch data for repository {owner}/{repo}. "
                "Please check if the repository exists and you are not rate-limited.",
            )

        analysis_result = analyze_commits(commits)
        return {
            "repository": f"{owner}/{repo}",
            "data": analysis_result,
        }

    return global_cache.get_or_fetch(cache_key, fetch)


@app.get("/contributors/{owner}/{repo}")
def contributors(owner: str, repo: str):
    cache_key = f"endpoint:contributors:{owner.lower()}:{repo.lower()}"

    def fetch():
        raw_data = get_contributors(owner, repo)
        if raw_data is None:
            raise HTTPException(
                status_code=404,
                detail=f"Could not fetch contributors for {owner}/{repo}. "
                "Please check if the repository exists and you are not rate-limited.",
            )
        return analyze_contributors(raw_data)

    return global_cache.get_or_fetch(cache_key, fetch)


@app.post("/api/ai/test")
@app.post("/ai/test")
def test_ai_connection():
    """Send a minimal prompt to Gemini and return latency and model metadata."""
    start_time = time.time()
    model_name = (os.getenv("MODEL_NAME") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    try:
        response = generate_llm_response(
            user_prompt="Respond with 'success'",
            system_prompt="You are a validation tester. Respond ONLY with the word 'success'.",
            max_tokens=10,
            temperature=0.0,
        )
        latency = time.time() - start_time
        return {
            "status": "success",
            "model": model_name,
            "latency_seconds": round(latency, 3),
            "response": response.strip(),
        }
    except Exception as e:
        latency = time.time() - start_time
        return {
            "status": "failure",
            "model": model_name,
            "latency_seconds": round(latency, 3),
            "error": str(e),
        }


if __name__ == "__main__":
    import uvicorn

    port = int((os.getenv("PORT") or "8000").strip() or "8000")
    uvicorn.run("main:app", host="0.0.0.0", port=port)




