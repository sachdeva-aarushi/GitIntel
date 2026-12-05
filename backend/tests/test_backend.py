import os
import sys
import unittest
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient  # noqa: E402
from google.api_core.exceptions import (  # noqa: E402
    DeadlineExceeded,
    PermissionDenied,
    ResourceExhausted,
)

import main  # noqa: E402
from ai.memory.session_memory import SessionStore  # noqa: E402
from ai.providers import gemini_provider  # noqa: E402
from analysis.commit_analysis import analyze_commit_velocity, analyze_commits  # noqa: E402
from analysis.contributor_analysis import analyze_contributors  # noqa: E402
from analysis.evolution_analysis import summarize_repository  # noqa: E402
from analysis.health_analysis import analyze_health  # noqa: E402
from analysis.risk_analysis import compute_risk  # noqa: E402
from utils.cache import RepoCache, global_cache  # noqa: E402


SAMPLE_COMMITS = [
    {"commit": {"author": {"date": "2026-01-10T10:00:00Z"}}},
    {"commit": {"author": {"date": "2026-01-10T12:00:00Z"}}},
    {"commit": {"author": {"date": "2026-01-11T09:00:00Z"}}},
]

SAMPLE_CONTRIBUTORS = [
    {"login": "alice", "contributions": 70},
    {"login": "bob", "contributions": 20},
    {"login": "carol", "contributions": 10},
]

SAMPLE_PRS = [
    {"state": "open", "created_at": "2026-01-01T00:00:00Z"},
    {
        "state": "closed",
        "created_at": "2026-01-01T00:00:00Z",
        "merged_at": "2026-01-01T10:00:00Z",
        "closed_at": "2026-01-01T10:00:00Z",
    },
]

SAMPLE_ISSUES = [
    {"state": "open", "created_at": "2026-01-02T00:00:00Z"},
    {
        "state": "closed",
        "created_at": "2026-01-02T00:00:00Z",
        "closed_at": "2026-01-03T00:00:00Z",
    },
]

SAMPLE_METADATA = {
    "full_name": "octocat/hello-world",
    "description": "Sample repo",
    "language": "Python",
    "stargazers_count": 100,
    "forks_count": 20,
    "open_issues_count": 5,
    "default_branch": "main",
}


class TestAnalyzers(unittest.TestCase):
    def test_analyze_commits_single_day_no_nan(self):
        single_day = [{"commit": {"author": {"date": "2026-01-10T10:00:00Z"}}}]
        res = analyze_commits(single_day)
        self.assertEqual(res["total_commits"], 1)
        self.assertEqual(res["summary"]["std_dev_commits"], 0.0)

    def test_analyze_commit_velocity_empty_and_malformed(self):
        self.assertEqual(analyze_commit_velocity([]), {"days": [], "counts": []})
        self.assertEqual(analyze_commit_velocity([{"bad": "data"}]), {"days": [], "counts": []})

    def test_analyze_contributors_empty_and_valid(self):
        empty = analyze_contributors(None)
        self.assertEqual(empty["bus_factor"], 0)
        self.assertEqual(empty["contributors"], [])

        valid = analyze_contributors(SAMPLE_CONTRIBUTORS)
        self.assertEqual(valid["bus_factor"], 1)
        self.assertEqual(valid["top_contributor_percentage"], 70.0)

    def test_analyze_health_preserves_status_and_caps_heatmap(self):
        many_files = [{"path": f"src/file_{i}.py"} for i in range(500)]
        res = analyze_health(
            SAMPLE_COMMITS,
            SAMPLE_CONTRIBUTORS,
            SAMPLE_PRS,
            SAMPLE_ISSUES,
            files=many_files,
            actual_open_issues=4,
            actual_open_prs=1,
        )
        self.assertIn(res["status"], ("Healthy", "Moderate", "Risky"))
        self.assertEqual(len(res["dependency_heatmap"]), 200)

    def test_compute_risk_handles_none_inputs(self):
        res = compute_risk(None, None, None, None)
        self.assertEqual(res["activity_risk"]["level"], "HIGH")

    def test_summarize_repository_handles_none_inputs(self):
        res = summarize_repository(None, None, None, None, None)
        self.assertEqual(res["total_files"], 0)
        self.assertEqual(res["total_pull_requests"], 0)


class TestCacheAndMemory(unittest.TestCase):
    def test_repo_cache_lru_eviction(self):
        cache = RepoCache(default_ttl=60, max_entries=2)
        cache.set("a", 1)
        cache.set("b", 2)
        self.assertEqual(cache.get("a"), (True, 1))
        cache.set("c", 3)
        self.assertEqual(cache.get("b"), (False, None))
        self.assertEqual(cache.get("a"), (True, 1))
        self.assertEqual(cache.get("c"), (True, 3))

    def test_session_store_retains_recent_turns_across_cleanup(self):
        store = SessionStore(max_sessions=10, ttl_seconds=600)
        store._last_cleanup = 0
        sess = store.get_or_create("s1", "octocat/hello-world")
        self.assertIsNotNone(store.get("s1"))
        self.assertEqual(sess.repository, "octocat/hello-world")


class TestLLMPipeline(unittest.TestCase):
    def setUp(self):
        gemini_provider._configured_api_key = None

    def test_missing_api_key_raises_runtime_error(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                gemini_provider.generate_response("hello")
            self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_provider_handles_auth_rate_timeout_and_blocked_text(self):
        fake_model = MagicMock()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}, clear=False):
            with patch("ai.providers.gemini_provider.genai.configure"), patch(
                "ai.providers.gemini_provider.genai.GenerativeModel", return_value=fake_model
            ):
                fake_model.generate_content.side_effect = PermissionDenied("bad key")
                with self.assertRaises(RuntimeError) as ctx:
                    gemini_provider.generate_response("hi")
                self.assertIn("authentication failed", str(ctx.exception))

                fake_model.generate_content.side_effect = ResourceExhausted("quota")
                with self.assertRaises(RuntimeError) as ctx:
                    gemini_provider.generate_response("hi")
                self.assertIn("rate limit", str(ctx.exception))

                fake_model.generate_content.side_effect = DeadlineExceeded("timeout")
                with self.assertRaises(RuntimeError) as ctx:
                    gemini_provider.generate_response("hi")
                self.assertIn("timed out", str(ctx.exception))

                blocked_resp = MagicMock()
                type(blocked_resp).text = property(lambda _self: (_ for _ in ()).throw(ValueError("blocked")))
                blocked_resp.candidates = [MagicMock(finish_reason="SAFETY")]
                fake_model.generate_content.side_effect = None
                fake_model.generate_content.return_value = blocked_resp
                with self.assertRaises(RuntimeError) as ctx:
                    gemini_provider.generate_response("hi")
                self.assertIn("SAFETY", str(ctx.exception))


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self):
        global_cache._cache.clear()
        self.client = TestClient(main.app)

    def test_root_and_health(self):
        r_root = self.client.get("/")
        self.assertEqual(r_root.status_code, 200)
        self.assertEqual(r_root.json()["status"], "API running")

        with patch("main.get_rate_limit", return_value={"limit": 60, "remaining": 59, "reset_at": 0}):
            r_health = self.client.get("/health")
            self.assertEqual(r_health.status_code, 200)
            body = r_health.json()
            self.assertEqual(body["status"], "healthy")
            self.assertIn("gemini_api_key_configured", body)

    def test_missing_repo_returns_404_across_routers(self):
        with patch("routers.overview_router.get_repo_metadata", return_value=None):
            self.assertEqual(self.client.get("/repo/overview/no/repo").status_code, 404)
        with patch("routers.health_router.get_repo_metadata", return_value=None):
            self.assertEqual(self.client.get("/repo/health/no/repo").status_code, 404)
        with patch("routers.risk_router.get_repo_metadata", return_value=None):
            self.assertEqual(self.client.get("/risk/no/repo").status_code, 404)
        with patch("routers.structure_router.get_repo_metadata", return_value=None):
            self.assertEqual(self.client.get("/repo/structure/no/repo").status_code, 404)
        with patch("main.get_contributors", return_value=None):
            self.assertEqual(self.client.get("/contributors/no/repo").status_code, 404)
        with patch("routers.structure_router.get_file_content", return_value=None):
            self.assertEqual(self.client.get("/repo/file/no/repo?path=README.md").status_code, 404)
        with patch("routers.structure_router.get_file_content", return_value=[{"name": "src"}]):
            self.assertEqual(self.client.get("/repo/file/octo/repo?path=src").status_code, 400)

    def test_ai_test_without_key_returns_failure_payload(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            gemini_provider._configured_api_key = None
            res = self.client.post("/ai/test")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["status"], "failure")

    def test_ai_summary_and_question_with_mocked_llm_and_github(self):
        patches = [
            patch("ai.services.repo_ai_analysis.get_commits", return_value=SAMPLE_COMMITS),
            patch("ai.services.repo_ai_analysis.get_contributors", return_value=SAMPLE_CONTRIBUTORS),
            patch("ai.services.repo_ai_analysis.get_pull_requests", return_value=SAMPLE_PRS),
            patch("ai.services.repo_ai_analysis.get_issues", return_value=SAMPLE_ISSUES),
            patch("ai.services.repo_ai_analysis.get_repo_metadata", return_value=SAMPLE_METADATA),
            patch("ai.services.repo_ai_analysis.get_repo_languages", return_value={"Python": 1000}),
            patch("ai.services.repo_ai_analysis.get_repo_tree", return_value={"tree": [{"path": "app.py", "type": "blob"}]}),
            patch("ai.services.repo_ai_analysis.get_open_prs_count", return_value=1),
            patch("ai.services.repo_ai_analysis.generate_llm_response", side_effect=["Summary OK", "Tab A", "Tab B"]),
        ]
        for p in patches:
            p.start()
        try:
            r_sum = self.client.post("/ai/summary", json={"owner": "octocat", "repo": "hello-world"})
            self.assertEqual(r_sum.status_code, 200)
            self.assertEqual(r_sum.json()["ai_summary"], "Summary OK")

            r_q1 = self.client.post(
                "/ai/question",
                json={
                    "owner": "octocat",
                    "repo": "hello-world",
                    "question": "Explain this",
                    "dashboard_context": {"activeTab": "Health Insights"},
                },
            )
            r_q2 = self.client.post(
                "/ai/question",
                json={
                    "owner": "octocat",
                    "repo": "hello-world",
                    "question": "Explain this",
                    "dashboard_context": {"activeTab": "Risk Analysis"},
                },
            )
            self.assertEqual(r_q1.status_code, 200)
            self.assertEqual(r_q2.status_code, 200)
            self.assertEqual(r_q1.json()["answer"], "Tab A")
            self.assertEqual(r_q2.json()["answer"], "Tab B")
        finally:
            for p in patches:
                p.stop()


if __name__ == "__main__":
    unittest.main()
