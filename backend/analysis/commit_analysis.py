import pandas as pd
from typing import List, Dict


def analyze_commits(commits: List[Dict]) -> Dict:
    if not commits:
        return {"dates": [], "counts": [], "total_commits": 0}

    commit_dates = []
    for commit in commits:
        try:
            timestamp = commit['commit']['author']['date']
            commit_dates.append(timestamp)
        except (KeyError, TypeError):
            continue

    if not commit_dates:
        return {"dates": [], "counts": [], "total_commits": 0}

    df = pd.DataFrame({'date': commit_dates})

    df['date'] = pd.to_datetime(df['date'])

    df['date'] = df['date'].dt.date

    # Count commits per day
    daily_counts = df['date'].value_counts().sort_index()

    # Convert to lists for JSON response
    dates = [str(date) for date in daily_counts.index]
    counts = daily_counts.values.tolist()
    daily_df = pd.DataFrame({"date": dates,"count": counts})

    daily_df["date"] = pd.to_datetime(daily_df["date"])
    avg_commits_per_day = float(daily_df["count"].mean())
    std_dev_raw = daily_df["count"].std()
    std_dev_commits = 0.0 if pd.isna(std_dev_raw) else float(std_dev_raw)

    most_active_row = daily_df.loc[daily_df["count"].idxmax()]
    most_active_day = {"date": str(most_active_row["date"].date()), "commits": int(most_active_row["count"])}

    daily_df["weekday"] = daily_df["date"].dt.day_name()

    weekday_distribution = (
        daily_df.groupby("weekday")["count"]
        .sum()
        .reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        .fillna(0)
        .astype(int)
        .to_dict()
    )

    return {
        "dates": dates,
        "counts": counts,
        "total_commits": len(commit_dates),
        "summary": {
            "avg_commits_per_day": round(avg_commits_per_day, 2),
            "std_dev_commits": round(std_dev_commits, 2),
            "most_active_day": most_active_day,
            "weekday_distribution": weekday_distribution,
        },
    }


def analyze_commit_velocity(commits):
    if not commits:
        return {"days": [], "counts": []}

    commit_dates = []

    for commit in commits:
        try:
            timestamp = commit['commit']['author']['date']
            commit_dates.append(timestamp)
        except (KeyError, TypeError):
            continue

    if not commit_dates:
        return {"days": [], "counts": []}

    df = pd.DataFrame({'date': pd.to_datetime(commit_dates)})

    df['day'] = df['date'].dt.date.astype(str)

    daily_counts = df['day'].value_counts().sort_index()

    return {
        "days": daily_counts.index.tolist(),
        "counts": daily_counts.values.tolist(),
    }

