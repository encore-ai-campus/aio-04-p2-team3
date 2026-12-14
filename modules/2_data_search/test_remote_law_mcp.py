"""Remote fallback accepts only exact, dated legal evidence."""
import importlib
import unittest
from datetime import date
from unittest.mock import patch
import httpx

remote = importlib.import_module("modules.2_data_search.remote_law_mcp")
search = importlib.import_module("2_data_search.search")


class RemoteLawMcpTest(unittest.TestCase):
    def test_streamable_http_sse_result(self):
        request = httpx.Request("POST", remote.ENDPOINT)
        response = httpx.Response(200, request=request,
            headers={"content-type": "text/event-stream"},
            text='event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{"content":[]}}\n\n')
        self.assertEqual(remote._message(response)["result"], {"content": []})

    def test_article_requires_exact_law_article_and_effective_date(self):
        body = "법령명: 근로기준법\n시행일: 20250101\n\n제56조(연장·야간 및 휴일 근로)\n① 사용자는 연장근로에 대하여 가산하여 지급한다."
        self.assertEqual(remote._article(body, "근로기준법", "제56조", date(2026, 12, 14))["verified"], "verified")
        self.assertIsNone(remote._article(body, "최저임금법", "제56조", date(2026, 12, 14)))
        self.assertIsNone(remote._article(body, "근로기준법", "제55조", date(2026, 12, 14)))
        self.assertIsNone(remote._article(body, "근로기준법", "제56조", date(2024, 12, 14)))

    def test_fallback_uses_only_curated_article_candidates(self):
        body = "법령명: 근로기준법\n시행일: 20250101\n\n제56조(연장·야간 및 휴일 근로)\n① 사용자는 연장근로에 대하여 가산하여 지급한다."
        article = remote._article(body, "근로기준법", "제56조", date(2026, 12, 14))
        with patch.object(remote, "fetch_articles", return_value=[article]) as fetch:
            result = search._remote_fallback("근로기준법 제56조", None,
                [("근로기준법", "제56조", "근로기준법 제56조")], (), [], [], None,
                {("근로기준법", "제56조"): 100}, date(2026, 12, 14), 8,
                {"reference_date": "2026-12-14"}, "direct rejected")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["sources"][0]["article"], "제56조")
        self.assertTrue(result["data"]["issue_links"][0]["law_refs"])
        self.assertEqual(fetch.call_args.args[0], [("근로기준법", "제56조")])

    def test_search_recovers_when_direct_api_is_unavailable(self):
        body = "법령명: 근로기준법\n시행일: 20250101\n\n제56조(연장·야간 및 휴일 근로)\n① 사용자는 연장근로에 대하여 가산하여 지급한다."
        article = remote._article(body, "근로기준법", "제56조", date(2026, 12, 14))
        with patch.object(search.drf, "LawAPI", side_effect=search.drf.LawAPIError("API rejected")), \
             patch.object(remote, "fetch_articles", return_value=[article]):
            result = search.search_law_articles("근로기준법 제56조", "2026-12-14")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"]["provider"], "remote_korean_law_mcp")
        self.assertTrue(result["data"]["issue_links"][0]["law_refs"])

    def test_m1_standalone_loader_does_not_raise_on_fallback(self):
        tools = importlib.import_module("1_agent_backend.agent.tools").get_registered_tools()
        standalone = tools["search_law_articles"]
        direct = standalone.__globals__["drf"]
        with patch.object(direct, "LawAPI", side_effect=direct.LawAPIError("API rejected")), \
             patch.object(remote, "fetch_articles", return_value=[]) as fetch:
            result = standalone("연장근로", "2026-12-14")
        self.assertEqual(result["status"], "error")
        self.assertTrue(fetch.called)


if __name__ == "__main__":
    unittest.main()
