"""Export to HTML after loading in a headless browser"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import default

from .web_exporter import PLAYWRIGHT_INSTALLED, WebExporter  # noqa: F401

__all__ = ("WebHTMLExporter",)


class WebHTMLExporter(WebExporter):
    """Writer designed to write to HTML files after rendering in a browser.

    This inherits from :class:`WebExporter`. It creates the HTML using the
    template machinery, then loads it in headless Chromium and saves the
    resulting page.
    """

    export_from_notebook = "HTML via Browser"

    @default("template_name")
    def _template_name_default(self):
        return "webhtml"

    def run_playwright(self, html, _postprocess=None):
        """Run playwright."""

        async def _remove_scripts(page):
            # The scripts already ran; a browser that opens the file would run them again.
            await page.evaluate("document.querySelectorAll('script').forEach(s => s.remove())")
            return await page.content()

        return super().run_playwright(html, _postprocess=_postprocess or _remove_scripts)
