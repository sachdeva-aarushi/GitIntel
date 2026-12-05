def analyze_repo_structure(tree_data):
    tree_data = tree_data or {}
    files = 0
    folders = 0
    for item in tree_data.get("tree", []):
        if item.get("type") == "blob":
            files += 1
        elif item.get("type") == "tree":
            folders += 1
    return {
        "total_files": files,
        "total_folders": folders,
    }


def extract_tech_stack(languages_data):
    if not languages_data:
        return []
    return list(languages_data.keys())


def summarize_repository(
    metadata,
    languages,
    structure,
    pull_requests,
    issues,
    actual_open_prs=None,
    actual_open_issues=None,
):
    metadata = metadata or {}
    pull_requests = pull_requests or []
    issues = issues or []
    structure = structure or {"total_files": 0, "total_folders": 0}

    return {
        "repository": metadata.get("full_name"),
        "stars": metadata.get("stargazers_count", 0),
        "forks": metadata.get("forks_count", 0),
        "tech_stack": extract_tech_stack(languages),
        "languages": languages or {},
        "total_files": structure.get("total_files", 0),
        "total_folders": structure.get("total_folders", 0),
        "total_pull_requests": actual_open_prs if actual_open_prs is not None else len(pull_requests),
        "total_issues": actual_open_issues if actual_open_issues is not None else len(issues),
    }


def summarize_structure(tree_data):
    return analyze_repo_structure(tree_data)