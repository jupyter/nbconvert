"""Tests for the webhtml exporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import builtins
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook, new_output

from nbconvert.exporters.exporter import Exporter
from nbconvert.exporters.webhtml import PLAYWRIGHT_INSTALLED, WebHTMLExporter

from .base import ExportersTestsBase

real_import = builtins.__import__


def widget_notebook():
    view = {"model_id": "slider", "version_major": 2, "version_minor": 0}
    output = new_output("display_data", data={"application/vnd.jupyter.widget-view+json": view})
    state = {"state": {"slider": {}}, "version_major": 2, "version_minor": 0}
    return new_notebook(
        cells=[new_code_cell(outputs=[output])],
        metadata={"widgets": {"application/vnd.jupyter.widget-state+json": state}},
    )


def html_notebook(html):
    output = new_output("display_data", data={"text/html": html})
    return new_notebook(cells=[new_code_cell(outputs=[output])])


class FakeBrowser:
    executable_path: str = ""


def monkey_import_notfound(name, globals_ctx=None, locals_ctx=None, fromlist=(), level=0):
    if name == "playwright.async_api":
        msg = "Fake missing"
        raise ModuleNotFoundError(msg)
    return real_import(name, globals=globals_ctx, locals=locals_ctx, fromlist=fromlist, level=level)


class TestWebHTMLExporter(ExportersTestsBase):
    """Contains test functions for webhtml.py"""

    exporter_class = WebHTMLExporter  # type:ignore

    def test_output_extension_and_single_browser_render(self):
        exporter = WebHTMLExporter()
        with patch.object(exporter, "run_playwright", return_value="rendered") as run_playwright:
            output, resources = exporter.from_filename(self._get_notebook())

        assert output == "rendered"
        assert resources["output_extension"] == ".html"
        run_playwright.assert_called_once()

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export(self):
        """
        Can a TemplateExporter export something?
        """
        output, _resources = WebHTMLExporter(allow_chromium_download=True).from_filename(
            self._get_notebook()
        )
        assert "<html" in output

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_replaces_scripts_with_their_output(self):
        script = "<script>document.write('<b>' + 'written' + '</b>')</script>"
        output = new_output("display_data", data={"text/html": script})
        nb = new_notebook(cells=[new_code_cell(outputs=[output])])

        html, _resources = WebHTMLExporter(allow_chromium_download=True).from_notebook_node(nb)

        assert "<b>written</b>" in html
        assert "<script" not in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_keeps_form_control_values_that_scripts_set(self):
        form = (
            '<input id="typed"><input id="ticked" type="checkbox"><textarea id="written"></textarea>'
            '<select id="chosen"><option>first</option><option>second</option></select>'
            "<script>"
            "document.getElementById('typed').value = 'typed';"
            "document.getElementById('ticked').checked = true;"
            "document.getElementById('written').value = 'written';"
            "document.getElementById('chosen').value = 'second';"
            "</script>"
        )
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(form))

        assert '<input id="typed" value="typed">' in html
        assert '<input id="ticked" type="checkbox" checked="">' in html
        assert '<textarea id="written">written</textarea>' in html
        assert '<option selected="">second</option>' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_keeps_style_rules_that_scripts_insert(self):
        styled = (
            '<style id="inserted"></style>'
            "<script>"
            "document.getElementById('inserted').sheet.insertRule('.chart { position: absolute; }');"
            "</script>"
        )
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(styled))

        assert '<style id="inserted">.chart { position: absolute; }</style>' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_lets_svg_drawings_scale_down(self):
        drawing = (
            '<svg id="chart" width="1150" height="525"><rect width="1150" height="525"/></svg>'
        )
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(drawing))

        assert 'viewBox="0 0 1150 525"' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_saves_canvas_drawings_as_images(self):
        drawing = (
            '<canvas id="drawing" width="20" height="10"></canvas>'
            "<script>"
            "document.getElementById('drawing').getContext('2d').fillRect(0, 0, 20, 10);"
            "</script>"
        )
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(drawing))

        assert "<canvas" not in html
        assert re.search(r'<img [^>]*src="data:image/png;base64,', html)

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_keeps_shadow_root_content(self):
        shadow = (
            '<div id="host"></div>'
            "<script>"
            "document.getElementById('host').attachShadow({ mode: 'open' }).innerHTML = '<b>shadow</b>';"
            "</script>"
        )
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(shadow))

        assert (
            '<div id="host"><template shadowrootmode="open"><b>shadow</b></template></div>' in html
        )

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_keeps_adopted_stylesheets(self):
        shadow = """
        <div id="host"></div>
        <script>
          const root = document.getElementById("host").attachShadow({mode: "open"});
          root.innerHTML = '<div class="bar"></div>';
          const sheet = new CSSStyleSheet({media: "screen"});
          sheet.replaceSync(".bar { height: 24px; }");
          const disabled = new CSSStyleSheet({disabled: true});
          disabled.replaceSync(".bar { height: 0; }");
          document.adoptedStyleSheets = [sheet];
          root.adoptedStyleSheets = [sheet, disabled];
        </script>
        """
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(shadow))

        style = '<style media="screen">.bar { height: 24px; }</style>'
        assert html.count(style) == 2
        assert f'<div class="bar"></div>{style}</template>' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_removes_event_handler_attributes(self):
        image = """<img src="missing.png" alt="" onerror="this.after('handled')">"""
        exporter = WebHTMLExporter(allow_chromium_download=True)

        html, _resources = exporter.from_notebook_node(html_notebook(image))

        assert "onerror" not in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_waits_for_mathjax(self):
        mathjax_url = Path(self._get_files_path(), "delayed_mathjax.js").as_uri()
        exporter = WebHTMLExporter(allow_chromium_download=True, mathjax_url=mathjax_url)

        html, _resources = exporter.from_notebook_node(
            new_notebook(cells=[new_markdown_cell("$x$")])
        )

        assert 'class="typeset"' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_waits_for_widgets(self):
        widget_renderer_url = Path(self._get_files_path(), "delayed_widget_manager.js").as_uri()
        exporter = WebHTMLExporter(
            allow_chromium_download=True, widget_renderer_url=widget_renderer_url
        )

        html, _resources = exporter.from_notebook_node(widget_notebook())

        assert 'class="rendered"' in html

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_stops_waiting_for_widgets_that_do_not_render(self):
        idle_url = Path(self._get_files_path(), "idle_widget_manager.js").as_uri()
        exporter = WebHTMLExporter(
            allow_chromium_download=True, widget_renderer_url=idle_url, renderers_timeout=1000
        )

        with self.assertLogs(exporter.log, level="WARNING") as logs:
            exporter.from_notebook_node(widget_notebook())

        assert "did not finish within 1000 ms" in logs.output[0]

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_does_not_wait_for_widgets_when_the_timeout_is_zero(self):
        idle_url = Path(self._get_files_path(), "idle_widget_manager.js").as_uri()
        exporter = WebHTMLExporter(
            allow_chromium_download=True, widget_renderer_url=idle_url, renderers_timeout=0
        )

        with self.assertNoLogs(exporter.log, level="WARNING"):
            exporter.from_notebook_node(widget_notebook())

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    @pytest.mark.network
    def test_export_does_not_wait_for_widgets_when_the_widget_manager_fails_to_load(self):
        missing_url = Path(self._get_files_path(), "missing_widget_manager.js").as_uri()
        exporter = WebHTMLExporter(allow_chromium_download=True, widget_renderer_url=missing_url)

        with self.assertNoLogs(exporter.log, level="WARNING"):
            exporter.from_notebook_node(widget_notebook())

    @pytest.mark.skipif(not PLAYWRIGHT_INSTALLED, reason="Playwright not installed")
    def test_webhtml_without_chromium(self):
        """
        Generate HTML if chromium not present?
        """
        with (
            patch(
                "playwright.async_api._generated.Playwright.chromium", return_value=FakeBrowser()
            ),
            pytest.raises(RuntimeError, match="No suitable chromium executable"),
        ):
            WebHTMLExporter(allow_chromium_download=False).from_filename(self._get_notebook())

    def test_webhtml_without_playwright(self):
        """
        Generate HTML if playwright not installed?
        """
        base_exporter = Exporter()
        exporter = WebHTMLExporter()
        with open(self._get_notebook(), encoding="utf-8") as f:
            nb = base_exporter.from_file(f, resources={})[0]
        with (
            patch("builtins.__import__", monkey_import_notfound),
            pytest.raises(RuntimeError, match="Playwright is not installed"),
        ):
            exporter.from_notebook_node(nb)
