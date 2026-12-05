"""
AI-powered repository analysis orchestrator.

Coordinates: GitHub API -> Deterministic Analyzers -> Context Builder -> LLM.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Tuple

from services.github_service import (
    get_commits,
    get_contributors,
    get_pull_requests,
    get_issues,
    get_repo_metadata,
    get_repo_languages,
    get_repo_tree,
    get_open_prs_count,
)
from analysis.health_analysis import analyze_health
from analysis.contributor_analysis import analyze_contributors
from analysis.risk_analysis import compute_risk
from analysis.evolution_analysis import summarize_repository, analyze_repo_structure

from ai.services.context_builder import build_context
from ai.services.llm_service import generate_llm_response
from ai.utils.prompt_loader import load_prompt, load_system_prompt
from ai.core.orchestrator import AIOrchestrator

logger = logging.getLogger(__name__)

try:
    _SYSTEM_PROMPT = load_system_prompt("analyst")
except Exception:
    _SYSTEM_PROMPT = (
        "You are the GitIntel Repository Intelligence Analyst. "
        "Ground every answer in the Dashboard Snapshot and Structured Insights. "
        "Never claim data is missing when it exists in the provided context."
    )


def _get_int_env(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid integer for %s='%s'; using default %d", name, raw, default)
        return default


def _get_float_env(name: str, default: float) -> float:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("Invalid float for %s='%s'; using default %s", name, raw, default)
        return default


def _get_model_name() -> str:
    return (os.getenv("MODEL_NAME") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"


def _collect_repository_analytics(
    owner: str, repo: str
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Fetch GitHub repository data once and run all deterministic analyzers."""
    try:
        commits = get_commits(owner, repo) or []
        contributors = get_contributors(owner, repo) or []
        pull_requests = get_pull_requests(owner, repo) or []
        issues = get_issues(owner, repo) or []
        repo_metadata = get_repo_metadata(owner, repo)
    except Exception as e:
        logger.error("Failed to fetch data for %s/%s: %s", owner, repo, e)
        raise ValueError(f"Could not fetch repository data for {owner}/{repo}: {e}") from e

    if not repo_metadata:
        raise ValueError(f"Repository {owner}/{repo} not found or is inaccessible.")

    canonical_owner, canonical_repo = owner, repo
    if "full_name" in repo_metadata:
        parts = repo_metadata["full_name"].split("/")
        if len(parts) == 2:
            canonical_owner, canonical_repo = parts[0], parts[1]

    languages = {}
    structure = {"total_files": 0, "total_folders": 0}
    try:
        languages = get_repo_languages(canonical_owner, canonical_repo) or {}
        tree = get_repo_tree(canonical_owner, canonical_repo)
        structure = analyze_repo_structure(tree)
    except Exception:
        logger.warning("Could not fetch language/structure data for %s/%s", canonical_owner, canonical_repo)

    actual_open_prs = get_open_prs_count(canonical_owner, canonical_repo)
    open_issues_and_prs = repo_metadata.get("open_issues_count", 0)
    actual_open_issues = max(0, open_issues_and_prs - actual_open_prs)

    health_data = analyze_health(
        commits,
        contributors,
        pull_requests,
        issues,
        actual_open_issues=actual_open_issues,
        actual_open_prs=actual_open_prs,
    )
    contributor_data = analyze_contributors(contributors) if contributors else {}
    risk_data = compute_risk(
        contributors,
        pull_requests,
        issues,
        commits,
        actual_open_prs=actual_open_prs,
        actual_open_issues=actual_open_issues,
    )
    evolution_data = summarize_repository(
        metadata=repo_metadata,
        languages=languages,
        structure=structure,
        pull_requests=pull_requests,
        issues=issues,
        actual_open_prs=actual_open_prs,
        actual_open_issues=actual_open_issues,
    )

    return repo_metadata, health_data, contributor_data, risk_data, evolution_data


def analyze_repository_ai(owner: str, repo: str) -> Dict[str, Any]:
    """
    Perform AI-narrated analysis of a GitHub repository.

    Raises:
        ValueError: If the repository cannot be found or data is insufficient.
        RuntimeError: If the LLM call fails.
    """
    logger.info("Starting AI analysis for %s/%s", owner, repo)

    repo_metadata, health_data, contributor_data, risk_data, evolution_data = _collect_repository_analytics(
        owner, repo
    )

    context = build_context(
        health_data=health_data,
        contributor_data=contributor_data,
        risk_data=risk_data,
        evolution_data=evolution_data,
        repo_metadata=repo_metadata,
    )

    prompt_template = load_prompt("repo_summary")
    user_prompt = prompt_template.format(repo_data=context)

    ai_summary = generate_llm_response(
        user_prompt=user_prompt,
        system_prompt=_SYSTEM_PROMPT,
        max_tokens=_get_int_env("MAX_TOKENS", 1024),
        temperature=_get_float_env("TEMPERATURE", 0.3),
    )

    logger.info("AI analysis complete for %s/%s", owner, repo)

    return {
        "owner": owner,
        "repo": repo,
        "ai_summary": ai_summary,
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "model_used": _get_model_name(),
    }


def ask_repository_question_ai(
    owner: str,
    repo: str,
    question: str,
    dashboard_context: dict | None = None,
    session_id: str | None = None,
) -> Dict[str, Any]:
    """Answer a user question about a repository using its deterministic metrics."""
    logger.info("Answering AI question for %s/%s: %s", owner, repo, question[:50])

    repo_metadata, health_data, contributor_data, risk_data, evolution_data = _collect_repository_analytics(
        owner, repo
    )

    orchestrator_used = False
    try:
        orchestrator = AIOrchestrator()
        package = orchestrator.build_context_package(
            owner=owner,
            repo=repo,
            user_question=question,
            health_data=health_data,
            contributor_data=contributor_data,
            risk_data=risk_data,
            evolution_data=evolution_data,
            repo_metadata=repo_metadata,
            frontend_snapshot=dashboard_context,
            session_id=session_id,
        )
        user_prompt = orchestrator.render_prompt(package)

        answer = generate_llm_response(
            user_prompt=user_prompt,
            system_prompt=_SYSTEM_PROMPT,
            max_tokens=_get_int_env("MAX_TOKENS", 1536),
            temperature=_get_float_env("TEMPERATURE", 0.25),
        )

        orchestrator.record_turn(session_id, package, answer)
        orchestrator_used = True

    except Exception as exc:
        logger.warning("Orchestrator path failed, falling back: %s", exc)
        context = build_context(
            health_data=health_data,
            contributor_data=contributor_data,
            risk_data=risk_data,
            evolution_data=evolution_data,
            repo_metadata=repo_metadata,
        )
        user_prompt = (
            f"Repository Metrics Context:\n{context}\n\n"
            f"User Question:\n{question}\n\n"
            "Answer using the repository metrics. Reference visible charts when the question mentions them."
        )
        answer = generate_llm_response(
            user_prompt=user_prompt,
            system_prompt=_SYSTEM_PROMPT,
            max_tokens=_get_int_env("MAX_TOKENS", 1024),
            temperature=_get_float_env("TEMPERATURE", 0.3),
        )

    return {
        "owner": owner,
        "repo": repo,
        "question": question,
        "answer": answer,
        "model_used": _get_model_name(),
        "architecture": "v2_orchestrator" if orchestrator_used else "legacy_fallback",
    }

