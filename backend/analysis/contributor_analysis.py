import pandas as pd
from typing import List, Dict, Optional


def analyze_contributors(contributors_data: Optional[List[Dict]]) -> Dict:
    if not contributors_data:
        return {
            "contributors": [],
            "top_contributor_percentage": 0.0,
            "bus_factor": 0,
            "lorenz_curve": [],
        }

    df = pd.DataFrame(contributors_data)
    if "login" not in df.columns or "contributions" not in df.columns:
        return {
            "contributors": [],
            "top_contributor_percentage": 0.0,
            "bus_factor": 0,
            "lorenz_curve": [],
        }

    df = df[["login", "contributions"]].sort_values(by="contributions", ascending=False)
    total_commits = df["contributions"].sum()

    if total_commits <= 0:
        return {
            "contributors": [],
            "top_contributor_percentage": 0.0,
            "bus_factor": 0,
            "lorenz_curve": [],
        }

    df["percentage"] = (df["contributions"] / total_commits) * 100
    top_contributor_pct = float(df.iloc[0]["percentage"])

    # Bus factor: minimum contributors needed to reach 50% of commits
    cumulative = df["percentage"].cumsum()
    bus_factor = int((cumulative < 50).sum() + 1)

    lorenz_df = df.sort_values(by="percentage").copy()
    lorenz_df["cumulative_contributors"] = range(1, len(lorenz_df) + 1)
    lorenz_df["cumulative_contributors_pct"] = (
        lorenz_df["cumulative_contributors"] / len(lorenz_df) * 100
    )
    lorenz_df["cumulative_share"] = lorenz_df["percentage"].cumsum()

    return {
        "contributors": df.to_dict(orient="records"),
        "top_contributor_percentage": round(top_contributor_pct, 2),
        "bus_factor": bus_factor,
        "lorenz_curve": lorenz_df[["cumulative_contributors_pct", "cumulative_share"]].to_dict(orient="records"),
    }

