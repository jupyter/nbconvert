"""Tests for the webpdf exporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import builtins
from unittest.mock import Mock, patch

import pytest

from nbconvert.exporters.exporter import Exporter
from nbconvert.exporters.web_exporter import _run_coroutine
from nbconvert.exporters.webpdf import PLAYWRIGHT_INSTALLED, WebPDFExporter

from .base import ExportersTestsBase

real_import = builtins.__import__


class FakeBrowser:
    executable_path: str = ""


def test_run_coroutine_uses_asyncio_run_off_windows():
    coro = object()
    with (
        patch("nbconvert.exporters.web_exporter.IS_WINDOWS", False),
        patch("nbconvert.exporters.web_exporter.asyncio.run", return_value="done") as run,
    ):
        assert _run_coroutine(coro) == "done"
        run.assert_called_once_with(coro)


def test_run_coroutine_uses_proactor_loop_on_windows():
    coro = object()
    loop = Mock()
    loop.run_until_complete.return_value = "done"
    with (
        patch("nbconvert.exporters.web_exporter.IS_WINDOWS", True),
        patch(
            "nbconvert.exporters.web_exporter.asyncio.ProactorEventLoop",
            return_value=loop,
            create=True,
        ),
    ):
        assert _run_coroutine(coro) == "done"
        loop.run_until_complete.assert_called_once_with(coro)
        loop.close.assert_called_once_with()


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
