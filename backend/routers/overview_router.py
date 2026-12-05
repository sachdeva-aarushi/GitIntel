from fastapi import APIRouter, HTTPException
from services.github_service import (
    get_repo_metadata,
    get_repo_languages,
    get_repo_tree,
    get_pull_requests,
    get_issues,
    get_open_prs_count,
)
from analysis.evolution_analysis import (
    analyze_repo_structure,
    summarize_repository,
)
from utils.cache import global_cache

router = APIRouter(
    prefix="/repo",
    tags=["Repository Overview"],
)


@router.get("/overview/{owner}/{repo}")
def repository_overview(owner: str, repo: str):
    cache_key = f"endpoint:overview:{owner.lower()}:{repo.lower()}"

    def fetch():
        metadata = get_repo_metadata(owner, repo)
        if not metadata:
            raise HTTPException(
                status_code=404,
                detail=f"Repository {owner}/{repo} not found or is inaccessible.",
            )

        canonical_owner, canonical_repo = owner, repo
        if "full_name" in metadata:
            parts = metadata["full_name"].split("/")
            if len(parts) == 2:
                canonical_owner, canonical_repo = parts[0], parts[1]

        languages = get_repo_languages(canonical_owner, canonical_repo) or {}
        tree = get_repo_tree(canonical_owner, canonical_repo) or {"tree": []}
        pull_requests = get_pull_requests(canonical_owner, canonical_repo) or []
        issues = get_issues(canonical_owner, canonical_repo) or []

        actual_open_prs = get_open_prs_count(canonical_owner, canonical_repo)

        # GitHub's open_issues_count includes both open issues and open PRs
        open_issues_and_prs = metadata.get("open_issues_count", 0)
        actual_open_issues = max(0, open_issues_and_prs - actual_open_prs)

        structure = analyze_repo_structure(tree)

        return summarize_repository(
            metadata,
            languages,
            structure,
            pull_requests,
            issues,
            actual_open_prs=actual_open_prs,
            actual_open_issues=actual_open_issues,
        )

    return global_cache.get_or_fetch(cache_key, fetch)
