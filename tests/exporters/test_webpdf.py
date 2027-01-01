"""Tests for the webpdf exporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import asyncio
import builtins
import re
import sys
from unittest.mock import AsyncMock, patch

import pytest
from nbformat.v4 import new_code_cell, new_notebook

from nbconvert.exporters.exporter import Exporter
from nbconvert.exporters.html import HTMLExporter
from nbconvert.exporters.web_exporter import WebExporter, _run_coroutine
from nbconvert.exporters.webpdf import PLAYWRIGHT_INSTALLED, WebPDFExporter

from .base import ExportersTestsBase

real_import = builtins.__import__


class FakeBrowser:
    executable_path: str = ""


@pytest.mark.skipif(sys.platform != "win32", reason="NbConvertApp sets this policy only on Windows")
# Python 3.14 deprecates event loop policies.
@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_run_coroutine_starts_subprocess_under_selector_policy():
    async def start_subprocess():
        process = await asyncio.create_subprocess_exec(sys.executable, "-c", "pass")
        return await process.wait()

    policy = asyncio.get_event_loop_policy()
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type:ignore[attr-defined]
    try:
        assert _run_coroutine(start_subprocess()) == 0
    finally:
        asyncio.set_event_loop_policy(policy)


def monkey_import_notfound(name, globals_ctx=None, locals_ctx=None, fromlist=(), level=0):
    if name == "playwright.async_api":
        msg = "Fake missing"
        raise ModuleNotFoundError(msg)
    return real_import(name, globals=globals_ctx, locals=locals_ctx, fromlist=fromlist, level=level)


class TestWebPDFExporter(ExportersTestsBase):
    """Contains test functions for webpdf.py"""

    exporter_class = WebPDFExporter  # type:ignore

    def test_output_extension_and_single_browser_render(self):
        exporter = WebPDFExporter()
        with patch.object(exporter, "run_playwright", return_value=b"%PDF") as run_playwright:
            output, resources = exporter.from_filename(self._get_notebook())

        assert output == b"%PDF"
        assert resources["output_extension"] == ".pdf"
        run_playwright.assert_called_once()

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export(self):
        """
        Can a TemplateExporter export something?
        """
        output, _resources = WebPDFExporter(allow_chromium_download=True).from_filename(
            self._get_notebook()
        )
        assert output.startswith(b"%PDF")

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_long_code_wraps_only_when_printing(self):
        nb = new_notebook(cells=[new_code_cell("x = '" + "a" * 300 + "'")])
        html, _ = HTMLExporter().from_notebook_node(nb)

        async def check_layout(page):
            code = page.locator(".jp-InputArea-editor pre")
            assert await code.evaluate("el => el.scrollWidth <= el.clientWidth")
            print_height = await code.evaluate("el => el.clientHeight")
            await page.emulate_media(media="screen")
            assert await code.evaluate("el => el.clientHeight") < print_height

        WebPDFExporter(allow_chromium_download=True).run_playwright(html, check_layout)

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_without_pagination(self):
        """Export a notebook as a PDF with a custom page size."""
        output, _resources = WebPDFExporter(
            allow_chromium_download=True, paginate=False
        ).from_filename(self._get_notebook())
        assert output.startswith(b"%PDF-")
        assert re.findall(rb"/Count (\d+)", output) == [b"1"]

    def test_export_without_pagination_passes_size_in_pixels(self):
        """Playwright before 1.64 rejects a page size given as a number."""
        page = AsyncMock()
        page.evaluate.return_value = {"width": 800, "height": 30000}
        page.pdf.return_value = b"%PDF"

        def run_playwright(html, _postprocess):
            return asyncio.run(_postprocess(page))

        with patch.object(WebExporter, "run_playwright", side_effect=run_playwright):
            WebPDFExporter(paginate=False).from_filename(self._get_notebook())

        page.pdf.assert_awaited_once_with(print_background=True, width="800px", height="19200px")

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    def test_webpdf_without_chromium(self):
        """
        Generate PDFs if chromium not present?
        """
        with (
            patch(
                "playwright.async_api._generated.Playwright.chromium", return_value=FakeBrowser()
            ),
            pytest.raises(RuntimeError, match="No suitable chromium executable"),
        ):
            WebPDFExporter(allow_chromium_download=False).from_filename(self._get_notebook())

    def test_webpdf_without_playwright(self):
        """
        Generate PDFs if playwright not installed?
        """
        base_exporter = Exporter()
        exporter = WebPDFExporter()
        with open(self._get_notebook(), encoding="utf-8") as f:
            nb = base_exporter.from_file(f, resources={})[0]
        with (
            patch("builtins.__import__", monkey_import_notfound),
            pytest.raises(RuntimeError, match="Playwright is not installed"),
        ):
            exporter.from_notebook_node(nb)

    def test_webpdf_without_playwright_does_not_download_chromium(self):
        exporter = WebPDFExporter(allow_chromium_download=True)
        with open(self._get_notebook(), encoding="utf-8") as f:
            nb = Exporter().from_file(f, resources={})[0]
        with (
            patch("builtins.__import__", monkey_import_notfound),
            patch("subprocess.check_call") as check_call,
            pytest.raises(RuntimeError, match="Playwright is not installed"),
        ):
            exporter.from_notebook_node(nb)
        check_call.assert_not_called()
