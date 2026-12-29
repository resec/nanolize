# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The page language of the self-contained pages: render, dictionary coverage, switch, preview."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import viewer
from nanolize.public_view import render_public_preview
from nanolize.viewer import render_page, write_capability_view

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "nanolize" / "assets"
NODE = shutil.which("node")


def _node_dict():
    assert NODE
    out = subprocess.run([NODE, "-e", "console.log(JSON.stringify(require(process.argv[1])))",
                          str(ASSETS / "zh-CN.js")], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _visible_texts():
    source = (ASSETS / "viewer.html").read_text(encoding="utf-8")
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>", "", source, flags=re.S)
    found = set()
    for match in re.finditer(r">([^<>]+)<", body):
        text = match.group(1).strip()
        if text and re.search(r"[A-Za-z]{2,}", text) and not text.startswith("nanolize"):
            found.add(text.replace("&amp;", "&"))
    for match in re.finditer(r'(?:placeholder|aria-label|title)="([^"]*)"', body):
        text = match.group(1).strip()
        if text and re.search(r"[A-Za-z]{2,}", text) and text != "Language":
            found.add(text.replace("&amp;", "&"))
    found.discard("__NANOLIZE_TITLE__ · nanolize Capability Planner")
    return found


class PageLanguageTests(unittest.TestCase):
    def test_render_page_writes_the_page_language_and_the_switch(self):
        english = render_page("Demo", {"plan": {}})
        self.assertIn('<html lang="en">', english)
        self.assertIn('id="language-switch"', english)
        self.assertIn("NanolizeI18n.boot();", english)
        chinese = render_page("Demo", {"plan": {}}, language="zh-CN")
        self.assertIn('<html lang="zh-CN">', chinese)
        self.assertIn("NanolizeI18n.register(dict)", chinese)
        self.assertIn('"Submit \\u5e76\\u542f\\u52a8"', chinese)  # the dictionary is inlined ASCII-escaped
        self.assertNotRegex(english, r"[\u4e00-\u9fff]")  # an English page keeps no Chinese character
        with self.assertRaisesRegex(ValueError, "language must be one of"):
            render_page("Demo", {}, language="fr")

    def test_write_capability_view_keeps_the_requested_language(self):
        from test_viewer import example_plan
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "view.html"
            write_capability_view(example_plan(), output, {"note": "x"}, language="zh-CN")
            document = output.read_text(encoding="utf-8")
            self.assertIn('<html lang="zh-CN">', document)

    def test_a_job_result_page_is_written_in_the_review_language(self):
        from test_viewer import example_plan
        from nanolize import execution
        with tempfile.TemporaryDirectory() as temporary:
            chinese = Path(temporary) / "zh"
            chinese.mkdir()
            execution._result_view({"job_dir": str(chinese), "language": "zh-CN"}, example_plan(), {})
            document = (chinese / "result.html").read_text(encoding="utf-8")
            self.assertIn('<html lang="zh-CN">', document)
            self.assertIn('"Submit \\u5e76\\u542f\\u52a8"', document)  # the dictionary is inlined ASCII-escaped
        with tempfile.TemporaryDirectory() as temporary:
            english = Path(temporary) / "en"
            english.mkdir()
            execution._result_view({"job_dir": str(english)}, example_plan(), {})
            document = (english / "result.html").read_text(encoding="utf-8")
            self.assertIn('<html lang="en">', document)
            self.assertNotRegex(document, r"[\u4e00-\u9fff]")

    def test_chinese_dictionary_covers_viewer_static_texts(self):
        if not NODE:
            self.skipTest("node is not installed")
        dictionary = _node_dict()
        missing = sorted(text for text in _visible_texts() if text not in dictionary)
        self.assertEqual(missing, [])

    def test_public_preview_keeps_the_language_of_the_page_it_was_made_from(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            for language in ("en", "zh-CN"):
                source = Path(temporary) / ("view-%s.html" % language)
                source.write_text('<html lang="%s"><body></body></html>' % language, encoding="utf-8")
                plan = {"schema_version": 1, "operation": "capability_plan", "name": "Demo"}
                with patch("nanolize.public_view._read_payload", return_value={"plan": plan}), \
                     patch("nanolize.public_view._public_plan", return_value=plan), \
                     patch("nanolize.public_view._public_verification", return_value=None):
                    page = render_public_preview(source, "2030-01-01T00:00:00Z").decode("utf-8")
                self.assertIn('<html lang="%s">' % language, page)
                self.assertIn("TEMPORARY · PUBLIC", page)
                self.assertIn("Temporary public preview", page)

    def test_i18n_runtime_behaves_as_tested(self):
        if not NODE:
            self.skipTest("node is not installed")
        result = subprocess.run([NODE, str(ROOT / "tests" / "i18n_runtime.test.cjs")],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_run_pages_serve_the_switch_and_the_runtime(self):
        from nanolize import run_dashboard
        self.assertIn("/i18n.js", run_dashboard._ASSETS)
        self.assertIn("/zh-CN-server.js", run_dashboard._ASSETS)
        for name in ("run-overview.html", "run-dashboard.html"):
            page = (ASSETS / name).read_text(encoding="utf-8")
            self.assertIn('<script src="/i18n.js"></script>', page)
            self.assertIn('<script src="/zh-CN-server.js"></script>', page)
            self.assertIn('id="language-switch"', page)

    def test_review_review_language_rejects_unknown_values_before_anything_runs(self):
        from nanolize.execution_server import start_execution_review
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "language must be one of"):
                start_execution_review(".", "capabilities.json", Path(temporary) / "state",
                                       allow_execution=True, language="fr")

    def test_review_cli_offers_chinese_and_mcp_takes_a_language(self):
        import inspect
        from nanolize import cli, mcp_server
        self.assertIn("language", inspect.signature(mcp_server.start_execution_review).parameters)
        options = cli._parser().parse_args(["review", ".", "--capabilities", "c.json", "--state-root", "s", "--cn"])
        self.assertEqual(options.language, "zh-CN")

    def test_report_cli_offers_chinese_and_the_site_keeps_it(self):
        from unittest.mock import patch
        from nanolize import cli, report_site
        parser = cli._parser()
        self.assertEqual(parser.parse_args(["report", ".", "--verification", "v.json"]).language, "en")
        self.assertEqual(parser.parse_args(["report", ".", "--verification", "v.json", "--cn"]).language, "zh-CN")
        plan = {"schema_version": 1, "operation": "capability_plan", "name": "Demo", "capabilities": []}
        data = {"schema_version": 1, "operation": "nanolize_report", "report_id": "r" * 64, "nodes": []}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            with patch("nanolize.report_site._build", return_value=(data, plan, {"note": "x"})):
                receipt = report_site.write_report_site(root, "v.json", Path(temporary) / "site", language="zh-CN")
            document = Path(receipt["index_path"]).read_text(encoding="utf-8")
            self.assertIn('<html lang="zh-CN">', document)
            self.assertIn("NanolizeI18n.register(dict)", document)

    def test_chinese_content_of_report_selection_and_run_pages(self):
        if not NODE:
            self.skipTest("node is not installed")
        result = subprocess.run([NODE, str(ROOT / "tests" / "zh_content.test.cjs")],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
