"""Base class for exporters that render the notebook in a headless browser"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import asyncio
import concurrent.futures
import os
import subprocess
import sys
import tempfile
from importlib import util as importlib_util

from traitlets import Bool, Int, List, Unicode

from .html import HTMLExporter

PLAYWRIGHT_INSTALLED = importlib_util.find_spec("playwright") is not None
IS_WINDOWS = os.name == "nt"

# Resolves when MathJax has typeset the page and each widget view that has a model is rendered.
# The widget manager reports no end, so the script looks for the element it renders each view in.
WAIT_FOR_RENDERERS = """
async (failedUrls) => {
  const mathjax = window.MathJax;
  if (mathjax && mathjax.Hub && mathjax.Hub.Queue) {
    await new Promise((resolve) => mathjax.Hub.Queue(resolve));
  } else if (mathjax && mathjax.startup && mathjax.startup.promise) {
    await mathjax.startup.promise;
  }
  const parse = (script) => {
    try {
      return JSON.parse(script.textContent);
    } catch {
      return {};
    }
  };
  const state = document.querySelector('script[type="application/vnd.jupyter.widget-state+json"]');
  const models = (state && parse(state).state) || {};
  const views = [...document.querySelectorAll('script[type="application/vnd.jupyter.widget-view+json"]')];
  const rendered = (view) => {
    const area = view.previousElementSibling;
    return area !== null && area.classList.contains("widget-subarea") && area.childElementCount > 0;
  };
  const expected = views.filter((view) => parse(view).model_id in models);
  // The template appends the widget manager script to <body>; without it no view renders.
  const managers = [...document.querySelectorAll("body > script[src]")];
  if (managers.some((script) => failedUrls.includes(script.src))) {
    return;
  }
  while (!expected.every(rendered)) {
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
}
"""


def _run_coroutine(coro):
    """Run a coroutine on an event loop compatible with Playwright."""
    if IS_WINDOWS and hasattr(asyncio, "ProactorEventLoop"):
        loop = asyncio.ProactorEventLoop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
    return asyncio.run(coro)


class WebExporter(HTMLExporter):
    """Base class for WebHTMLExporter and WebPDFExporter.

    It creates the HTML using the template machinery, then loads it in
    headless Chromium with playwright.
    """

    _media_type = "screen"
    _output_format = "HTML"

    allow_chromium_download = Bool(
        False,
        help="Whether to allow downloading Chromium if no suitable version is found on the system.",
    ).tag(config=True)

    page_render_timeout = Int(
        100,
        help="""
        Time to wait for the page to render before serializing the output, in milliseconds.
        Increase this value if your notebook has complex JavaScript output that needs
        more time to load.
        """,
    ).tag(config=True)

    renderers_timeout = Int(
        10000,
        help="""
        Longest time to wait for MathJax and the widgets to finish rendering, in milliseconds.
        Set it to 0 to save the page without waiting, for example when the page cannot load
        them without network access.
        """,
    ).tag(config=True)

    disable_sandbox = Bool(
        False,
        help="""
        Disable chromium security sandbox during browser-based conversion.

        WARNING: This could cause arbitrary code execution in specific circumstances,
        where JS in your notebook can execute serverside code! Please use with
        caution.

        ``https://github.com/puppeteer/puppeteer/blob/main@%7B2020-12-14T17:22:24Z%7D/docs/troubleshooting.md#setting-up-chrome-linux-sandbox``
        has more information.

        This is required for webhtml and webpdf to work inside most container environments.
        """,
    ).tag(config=True)

    browser_args = List(
        Unicode(),
        help="""
        Additional arguments to pass to the browser.

        These arguments will be passed directly to the browser launch method
        and can be used to customize browser behavior beyond the default settings.
        """,
    ).tag(config=True)

    def run_playwright(self, html, _postprocess=None):
        """Run playwright."""

        async def main(temp_file):
            """Run main playwright script."""

            try:
                from playwright.async_api import (  # type: ignore[import-not-found] # noqa: PLC0415,
                    async_playwright,
                )
            except ModuleNotFoundError as e:
                msg = (
                    "Playwright is not installed to support browser-based conversion. "
                    "Please install `nbconvert[webhtml]` or `nbconvert[webpdf]` to enable it."
                )
                raise RuntimeError(msg) from e

            if self.allow_chromium_download:
                cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
                subprocess.check_call(cmd)  # noqa: S603

            playwright = await async_playwright().start()
            chromium = playwright.chromium

            args = list(self.browser_args)
            if self.disable_sandbox:
                args.append("--no-sandbox")

            try:
                browser = await chromium.launch(
                    handle_sigint=False, handle_sigterm=False, handle_sighup=False, args=args
                )
            except Exception as e:
                msg = (
                    "No suitable chromium executable found on the system. "
                    "Please use '--allow-chromium-download' to allow downloading one,"
                    "or install it using `playwright install chromium`."
                )
                await playwright.stop()
                raise RuntimeError(msg) from e

            try:
                page = await browser.new_page()
                failed_urls = []
                page.on("requestfailed", lambda request: failed_urls.append(request.url))
                await page.emulate_media(media=self._media_type)
                await page.wait_for_timeout(100)
                await page.goto(f"file://{temp_file.name}", wait_until="networkidle")
                if self.renderers_timeout > 0:
                    try:
                        await asyncio.wait_for(
                            page.evaluate(WAIT_FOR_RENDERERS, failed_urls),
                            self.renderers_timeout / 1000,
                        )
                    except TimeoutError:
                        self.log.warning(
                            "MathJax or the widgets did not finish within %s ms, so the page is "
                            "saved as it is. Set %s.renderers_timeout to change the wait.",
                            self.renderers_timeout,
                            type(self).__name__,
                        )
                await page.wait_for_timeout(self.page_render_timeout)

                if _postprocess:
                    return await _postprocess(page)
                return await page.content()
            finally:
                try:
                    await browser.close()
                finally:
                    await playwright.stop()

        # Create a temporary file to pass the HTML code to Chromium:
        # Unfortunately, tempfile on Windows does not allow for an already open
        # file to be opened by a separate process. So we must close it first
        # before calling Chromium. We also specify delete=False to ensure the
        # file is not deleted after closing (the default behavior).
        temp_file = tempfile.NamedTemporaryFile(  # noqa: SIM115
            suffix=".html", delete=False
        )
        with temp_file:
            if isinstance(html, str):
                temp_file.write(html.encode("utf-8"))
            else:
                temp_file.write(html)
        try:
            with concurrent.futures.ThreadPoolExecutor() as pool:
                html_data = pool.submit(_run_coroutine, main(temp_file)).result()
        finally:
            # Ensure the file is deleted even if playwright raises an exception
            os.unlink(temp_file.name)
        return html_data

    def from_notebook_node(self, nb, resources=None, **kw):
        """Convert from a notebook node."""
        html, resources = super().from_notebook_node(nb, resources=resources, **kw)

        self.log.info("Building %s", self._output_format)
        html_data = self.run_playwright(html)
        self.log.info("%s successfully created", self._output_format)

        return html_data, resources
