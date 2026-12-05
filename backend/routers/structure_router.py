from fastapi import APIRouter, Query, HTTPException
from services.github_service import get_repo_metadata, get_repo_tree, get_file_content
from utils.helpers import build_tree_structure
from analysis.evolution_analysis import summarize_structure
from utils.cache import global_cache

router = APIRouter(
    prefix="/repo",
    tags=["Repository Structure"],
)


@router.get("/structure/{owner}/{repo}")
def get_structure(owner: str, repo: str):
    cache_key = f"endpoint:structure:{owner.lower()}:{repo.lower()}"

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

        tree_data = get_repo_tree(canonical_owner, canonical_repo) or {"tree": []}
        structure = summarize_structure(tree_data)
        tree = build_tree_structure(tree_data)

        return {
            "repository": f"{canonical_owner}/{canonical_repo}",
            "total_files": structure["total_files"],
            "total_folders": structure["total_folders"],
            "tree": tree,
        }

    return global_cache.get_or_fetch(cache_key, fetch)


@router.get("/file/{owner}/{repo}")
def get_file(owner: str, repo: str, path: str = Query(...)):
    file_data = get_file_content(owner, repo, path)
    if file_data is None:
        raise HTTPException(
            status_code=404,
            detail=f"File '{path}' not found in {owner}/{repo}.",
        )
    if isinstance(file_data, list):
        raise HTTPException(
            status_code=400,
            detail=f"Path '{path}' points to a directory, not a file.",
        )

    return {
        "name": file_data.get("name"),
        "path": file_data.get("path"),
        "content": file_data.get("content"),
        "encoding": file_data.get("encoding"),
    }