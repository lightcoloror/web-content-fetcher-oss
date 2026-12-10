from __future__ import annotations

import io
import json
import os
from types import SimpleNamespace
import unittest
from unittest import mock

from web_content_fetcher import cli
from web_content_fetcher.browser_fetch import BrowserFetchOptions, fetch_with_browser
from web_content_fetcher.core import DirectPayload, FetchRequest, FetchResult, fetch_content
from web_content_fetcher.document_router import classify_document_url
from web_content_fetcher.extractors import detect_upstream_error_page, quality_for, strip_data_uri_noise


class UsabilityAndErrorPageTests(unittest.TestCase):
    def test_github_unicorn_503_with_large_base64_fails_closed(self) -> None:
        fake_b64 = "data:image/png;base64," + ("A" * 98000)
        text = f"Unicorn! This page is taking way too long to load. Sorry about that. ![unicorn]({fake_b64})"
        stripped = strip_data_uri_noise(text)
        self.assertLess(len(stripped), 300)

        quality = quality_for(
            text,
            title="Unicorn! · GitHub",
            url="https://github.com/pingdotgg/t3code/blob/v0.1.13/docs/user/outside-agents.md",
            engine="html_extract",
            metadata={"http_status": 503},
        )
        self.assertEqual(quality["status"], "upstream_error_page")
        self.assertTrue(quality["upstream_error_page_detected"])
        self.assertEqual(quality["upstream_error_reason"], "github_503_unicorn")
        self.assertLess(quality["effective_text_chars"], 300)

        result = FetchResult(
            requested_url="https://github.com/pingdotgg/t3code/blob/v0.1.13/docs/user/outside-agents.md",
            final_url="https://github.com/pingdotgg/t3code/blob/v0.1.13/docs/user/outside-agents.md",
            status="partial",
            transport="direct",
            title="Unicorn! · GitHub",
            extracted_text=text,
            extraction_quality=quality,
            http_status=200,  # even if upstream or proxy returned 200 with Unicorn HTML
            transport_ok=True,
        )
        data = result.to_dict()
        self.assertEqual(data["status"], "failed")
        self.assertFalse(data["content_ok"])
        self.assertEqual(data["usability"]["tier"], "failed")
        self.assertFalse(data["usability"]["usable_for_review"])
        self.assertEqual(data["usability"]["failure_category"], "upstream_error_page")
        self.assertEqual(data["usability"]["upstream_error_reason"], "github_503_unicorn")

    def test_cloudflare_challenge_page_fails_closed(self) -> None:
        info = detect_upstream_error_page(
            "Checking your browser before accessing example.com. This process is automatic.",
            title="Just a moment...",
            url="https://example.com/docs",
            http_status=403,
        )
        self.assertTrue(info["detected"])
        self.assertEqual(info["reason"], "cloudflare_challenge")

    def test_normal_long_article_mentioning_503_is_not_flagged(self) -> None:
        article = (
            "# Debugging GitHub 503 Unicorn Errors\n\n"
            + ("This detailed engineering guide explains how to handle HTTP 503 Service Unavailable responses and retries safely. " * 30)
        )
        quality = quality_for(
            article,
            title="Debugging GitHub 503 Errors - Engineering Blog",
            url="https://blog.example.com/debugging-503",
            engine="trafilatura",
            metadata={"http_status": 200},
        )
        self.assertEqual(quality["status"], "ok")
        self.assertNotIn("upstream_error_page_detected", quality)

        result = FetchResult(
            requested_url="https://blog.example.com/debugging-503",
            final_url="https://blog.example.com/debugging-503",
            status="ok",
            transport="direct",
            title="Debugging GitHub 503 Errors - Engineering Blog",
            extracted_text=article,
            extraction_quality=quality,
            http_status=200,
            transport_ok=True,
        )
        data = result.to_dict()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["content_ok"])
        self.assertEqual(data["usability"]["tier"], "ok")
        self.assertTrue(data["usability"]["usable_for_review"])

    def test_partial_with_usable_body_preserves_fail_closed_and_marks_partial_usable(self) -> None:
        body = "# Orchestration CLI\n\n" + ("Detailed orchestration documentation paragraph with concrete CLI flags and examples. " * 35)
        result = FetchResult(
            requested_url="https://orca.dev/docs/cli/orchestration",
            final_url="https://orca.dev/docs/cli/orchestration",
            status="partial",
            transport="direct",
            title="Orchestration | Orca",
            extracted_text=body,
            extraction_quality={
                "status": "suspect_incomplete",
                "dom_link_text_missing": True,
                "text_chars": len(body),
            },
            errors=[
                "firecrawl_auto_fallback_skipped:missing_firecrawl_api_key_env",
                "extraction:browser_visible_dom_used",
            ],
            http_status=200,
            transport_ok=True,
        )
        data = result.to_dict()
        # Existing fail-closed contract strictly preserved:
        self.assertEqual(data["status"], "partial")
        self.assertFalse(data["content_ok"])
        # New structured usability block clearly distinguishes usable partial body:
        self.assertEqual(data["usability"]["tier"], "partial_usable")
        self.assertTrue(data["usability"]["usable_for_review"])
        self.assertEqual(data["usability"]["failure_category"], "partial_dom_gap")
        self.assertGreater(data["usability"]["effective_text_chars"], 2000)
        self.assertEqual(len(data["usability"]["non_fatal_notes"]), 2)
        self.assertEqual(data["usability"]["fatal_errors"], [])

    def test_ssl_transport_failure_classified_distinctly(self) -> None:
        result = FetchResult(
            requested_url="https://docs.t3.codes",
            final_url="https://docs.t3.codes",
            status="failed",
            transport="none",
            title="",
            extracted_text="",
            extraction_quality={"status": "empty", "text_chars": 0},
            errors=["direct:URLError:SSL: CERTIFICATE_VERIFY_FAILED: certificate has expired"],
            http_status=None,
            transport_ok=False,
        )
        data = result.to_dict()
        self.assertEqual(data["status"], "failed")
        self.assertFalse(data["content_ok"])
        self.assertEqual(data["usability"]["tier"], "failed")
        self.assertFalse(data["usability"]["usable_for_review"])
        self.assertEqual(data["usability"]["failure_category"], "ssl_error")

    def test_strip_data_uri_noise_preserves_following_prose(self) -> None:
        raw_text = "Prefix data:image/png;base64,iVBORw0KGgoAAAANSUhEUg== Following readable sentence."
        cleaned = " ".join(strip_data_uri_noise(raw_text).split())
        self.assertEqual(cleaned, "Prefix Following readable sentence.")

    def test_fetch_content_github_unicorn_with_base64_and_missing_links_fails_closed_without_fallback(self) -> None:
        fake_b64 = "data:image/png;base64," + ("A" * 98000)
        html = (
            "<html><head><title>Unicorn! · GitHub</title></head>"
            f"<body><main><img src=\"{fake_b64}\" alt=\"unicorn\">"
            "<p>Whoa there! This page is taking way too long to load. Sorry about that.</p>"
            "<a href=\"https://www.githubstatus.com\">GitHub Status</a></main></body></html>"
        )
        payload = DirectPayload(html.encode("utf-8"), "text/html; charset=utf-8", 200)
        url = "https://github.com/pingdotgg/t3code/blob/v0.1.13/docs/user/outside-agents.md"
        with mock.patch("web_content_fetcher.core.direct_fetch", return_value=(payload, "text/html", url)), \
             mock.patch("web_content_fetcher.core.browser_fetch", side_effect=AssertionError("browser fallback must not run")), \
             mock.patch("web_content_fetcher.core._try_auto_firecrawl_fallback", side_effect=AssertionError("firecrawl fallback must not run")):
            result = fetch_content(FetchRequest(url=url, backend="auto", check_robots=False))
        data = result.to_dict()
        self.assertEqual(data["status"], "failed")
        self.assertFalse(data["content_ok"])
        self.assertEqual(data["extraction_quality"]["status"], "upstream_error_page")
        self.assertTrue(data["extraction_quality"]["upstream_error_page_detected"])
        self.assertTrue(any("upstream_error_or_challenge:github_503_unicorn" in err for err in data["errors"]))
        self.assertEqual(data["usability"]["tier"], "failed")
        self.assertFalse(data["usability"]["usable_for_review"])
        self.assertEqual(data["usability"]["failure_category"], "upstream_error_page")

    def test_fetch_content_cloudflare_attention_required_and_502_fail_closed(self) -> None:
        cases = [
            (
                "<html><head><title>Attention Required!</title></head>"
                "<body><main><h1>Sorry, you have been blocked</h1><p>Cloudflare Ray ID: 1234</p></main></body></html>",
                200,
                "cloudflare_challenge",
            ),
            (
                "<html><head><title>502 Bad Gateway</title></head>"
                "<body><center><h1>502 Bad Gateway</h1></center><hr><center>nginx</center></body></html>",
                502,
                "http_502_error_page",
            ),
        ]
        for html, http_code, expected_reason in cases:
            with self.subTest(expected_reason=expected_reason):
                payload = DirectPayload(html.encode("utf-8"), "text/html", http_code)
                with mock.patch("web_content_fetcher.core.direct_fetch", return_value=(payload, "text/html", "https://example.test/page")), \
                     mock.patch("web_content_fetcher.core.browser_fetch", side_effect=AssertionError("browser fallback must not run")):
                    result = fetch_content(FetchRequest(url="https://example.test/page", backend="auto", check_robots=False))
                data = result.to_dict()
                self.assertEqual(data["status"], "failed")
                self.assertFalse(data["content_ok"])
                self.assertEqual(data["usability"]["failure_category"], "upstream_error_page")
                self.assertEqual(data["usability"]["upstream_error_reason"], expected_reason)

    def test_auto_fetch_partial_usable_suppresses_missing_firecrawl_error_noise(self) -> None:
        body_paragraphs = "".join(
            f"<p>Section {i}: Detailed engineering documentation explaining local orchestration and routing behavior clearly.</p>"
            for i in range(25)
        )
        html = (
            "<html><head><title>Docs</title></head><body><main>"
            f"<h1>Orchestration</h1>{body_paragraphs}"
            "<a href=\"/extra\">UnextractedNavLabel</a>"
            "</main></body></html>"
        )
        payload = DirectPayload(html.encode("utf-8"), "text/html", 200)
        url = "https://example.test/docs/orchestration"
        with mock.patch.dict(os.environ, {"FIRECRAWL_API_KEY": ""}), \
             mock.patch("web_content_fetcher.core.direct_fetch", return_value=(payload, "text/html", url)), \
             mock.patch("web_content_fetcher.core.browser_fetch", side_effect=TimeoutError("Page.goto: Timeout 15000ms exceeded.")), \
             mock.patch("web_content_fetcher.core.extract_content") as extract_mock:
            from web_content_fetcher.extractors import ExtractionResult, quality_for as real_quality_for
            extracted = "# Orchestration\n\n" + ("Detailed engineering documentation explaining local orchestration and routing behavior clearly.\n\n" * 20)
            extract_mock.return_value = ExtractionResult(
                text=extracted,
                engine="trafilatura",
                quality=real_quality_for(extracted, title="Docs", url=url, engine="trafilatura"),
            )
            result = fetch_content(FetchRequest(url=url, backend="auto", check_robots=False))

        data = result.to_dict()
        self.assertEqual(data["status"], "partial")
        self.assertFalse(data["content_ok"])
        self.assertFalse(any("missing_firecrawl_api_key_env" in err for err in data["errors"]))
        self.assertTrue(data["site_data"]["fallback"]["firecrawl_auto"]["skipped"])
        self.assertTrue(data["site_data"]["fallback"]["firecrawl_auto"]["non_fatal"])
        self.assertEqual(data["usability"]["tier"], "partial_usable")
        self.assertTrue(data["usability"]["usable_for_review"])
        self.assertEqual(data["usability"]["failure_category"], "partial_dom_gap")
        self.assertEqual(data["usability"]["fatal_errors"], [])
        self.assertTrue(any("missing_firecrawl_api_key_env:FIRECRAWL_API_KEY" in note for note in data["usability"]["non_fatal_notes"]))
        self.assertTrue(any("browser_fallback:TimeoutError" in note for note in data["usability"]["non_fatal_notes"]))

    def test_cli_exit_code_stays_fail_closed_while_exposing_usability_json(self) -> None:
        partial_result = FetchResult(
            requested_url="https://example.test/docs",
            final_url="https://example.test/docs",
            status="partial",
            transport="direct",
            title="Docs",
            extracted_text="Detailed body content. " * 30,
            extraction_quality={"status": "suspect_incomplete", "dom_link_text_missing": True, "text_chars": 690},
            http_status=200,
            transport_ok=True,
        )
        stdout = io.StringIO()
        with mock.patch("web_content_fetcher.cli.fetch_content", return_value=partial_result), \
             mock.patch("sys.stdout", stdout):
            code = cli.main(["fetch", "https://example.test/docs", "--format", "json"])
        self.assertEqual(code, 2)
        parsed = json.loads(stdout.getvalue())
        self.assertEqual(parsed["status"], "partial")
        self.assertFalse(parsed["content_ok"])
        self.assertEqual(parsed["usability"]["tier"], "partial_usable")
        self.assertTrue(parsed["usability"]["usable_for_review"])

    def test_default_browser_wait_until_is_domcontentloaded(self) -> None:
        self.assertEqual(FetchRequest("https://example.test").browser_wait_until, "domcontentloaded")
        self.assertEqual(BrowserFetchOptions("https://example.test").wait_until, "domcontentloaded")
        self.assertEqual(classify_document_url("https://example.test/guide").browser_wait_until, "domcontentloaded")
        parsed = cli.build_parser().parse_args(["fetch", "https://example.test"])
        self.assertEqual(parsed.wait_until, "domcontentloaded")

    def test_browser_fetch_continues_when_explicit_load_times_out_with_interactive_dom(self) -> None:
        fake_page = mock.AsyncMock()
        fake_page.url = "https://example.test/docs"
        fake_page.goto = mock.AsyncMock(side_effect=TimeoutError("Page.goto: Timeout 15000ms exceeded."))
        fake_page.evaluate = mock.AsyncMock(side_effect=["interactive", []])
        fake_page.content = mock.AsyncMock(return_value="<html><head><title>Docs</title></head><body><main><p>Loaded</p></main></body></html>")
        fake_page.title = mock.AsyncMock(return_value="Docs")
        fake_page.set_default_timeout = mock.Mock()

        fake_context = mock.AsyncMock()
        fake_context.pages = [fake_page]
        fake_context.close = mock.AsyncMock()

        fake_pw = mock.AsyncMock()
        fake_pw.chromium.launch_persistent_context = mock.AsyncMock(return_value=fake_context)

        class _FakeAsyncPlaywright:
            async def __aenter__(self):
                return fake_pw

            async def __aexit__(self, exc_type, exc, tb):
                return False

        fake_mod = SimpleNamespace(async_playwright=lambda: _FakeAsyncPlaywright())
        with mock.patch.dict("sys.modules", {"playwright": SimpleNamespace(async_api=fake_mod), "playwright.async_api": fake_mod}), \
             mock.patch("web_content_fetcher.browser_fetch._collect_visible_blocks", new=mock.AsyncMock(return_value=([], "", {}))), \
             mock.patch("web_content_fetcher.browser_fetch._dismiss_obstructive_overlays", new=mock.AsyncMock(return_value={"enabled": False, "clicked_count": 0})), \
             mock.patch("web_content_fetcher.browser_fetch._remove_hidden_extraction_noise", new=mock.AsyncMock(return_value={"enabled": False, "removed_count": 0})):
            out = fetch_with_browser(BrowserFetchOptions(url="https://example.test/docs", wait_until="load", headless=True))
        self.assertEqual(out.title, "Docs")
        self.assertEqual(out.visible_metrics["wait_until_used"], "load")
        self.assertEqual(out.visible_metrics["wait_until_fallback"], "load_timeout_continued_at_interactive")


if __name__ == "__main__":
    unittest.main()
