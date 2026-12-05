from fastapi import APIRouter, HTTPException
from services.github_service import (
    get_commits,
    get_contributors,
    get_pull_requests,
    get_issues,
    get_repo_tree,
    get_repo_metadata,
    get_open_prs_count,
)
from analysis.health_analysis import analyze_health
from utils.cache import global_cache

router = APIRouter(
    prefix="/repo",
    tags=["Health Analysis"],
)


@router.get("/health/{owner}/{repo}")
def get_repo_health(owner: str, repo: str):
    cache_key = f"endpoint:health:{owner.lower()}:{repo.lower()}"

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

        commits = get_commits(canonical_owner, canonical_repo) or []
        contributors = get_contributors(canonical_owner, canonical_repo) or []
        prs = get_pull_requests(canonical_owner, canonical_repo) or []
        issues = get_issues(canonical_owner, canonical_repo) or []

        try:
            tree_data = get_repo_tree(canonical_owner, canonical_repo) or {"tree": []}
            files = [item for item in tree_data.get("tree", []) if item.get("type") == "blob"]
        except Exception:
            files = []

        actual_open_prs = get_open_prs_count(canonical_owner, canonical_repo)
        open_issues_and_prs = metadata.get("open_issues_count", 0)
        actual_open_issues = max(0, open_issues_and_prs - actual_open_prs)

        try:
            health = analyze_health(
                commits=commits,
                contributors=contributors,
                prs=prs,
                issues=issues,
                files=files,
                actual_open_issues=actual_open_issues,
                actual_open_prs=actual_open_prs,
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to analyze health: {str(e)}")

        return {
            "repository": f"{canonical_owner}/{canonical_repo}",
            "health": health,
        }

    return global_cache.get_or_fetch(cache_key, fetch)
