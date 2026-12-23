"""Tests for SlidesExporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import pytest
from bs4 import BeautifulSoup
from nbformat import v4 as nbformat

from nbconvert.exporters.slides import SlidesExporter, _RevealMetadataPreprocessor

from .base import ExportersTestsBase


class TestSlidesExporter(ExportersTestsBase):
    """Tests for SlidesExporter"""

    exporter_class = SlidesExporter  # type:ignore
    should_include_raw = ["html"]  # type:ignore

    def test_constructor(self):
        """
        Can a SlidesExporter be constructed?
        """
        SlidesExporter()

    def test_export(self):
        """
        Can a SlidesExporter export something?
        """
        (output, _resources) = SlidesExporter().from_filename(self._get_notebook())
        assert len(output) > 0

    def test_export_reveal(self):
        """
        Can a SlidesExporter export using the 'reveal' template?
        """
        (output, _resources) = SlidesExporter().from_filename(self._get_notebook())
        assert len(output) > 0

    def build_notebook(self):
        """Build a reveal slides notebook in memory for use with tests."""
        outputs = [nbformat.new_output(output_type="stream", name="stdout", text="a")]

        slide_metadata = {"slideshow": {"slide_type": "slide"}}
        subslide_metadata = {"slideshow": {"slide_type": "subslide"}}
        fragment_metadata = {"slideshow": {"slide_type": "fragment"}}

        cells = [
            nbformat.new_code_cell(source="", execution_count=1, outputs=outputs),
            nbformat.new_markdown_cell(source="", metadata=slide_metadata),
            nbformat.new_code_cell(source="", execution_count=2, outputs=outputs),
            nbformat.new_markdown_cell(source="", metadata=slide_metadata),
            nbformat.new_markdown_cell(source="", metadata=subslide_metadata),
            nbformat.new_markdown_cell(source="", metadata=fragment_metadata),
            nbformat.new_code_cell(source="", execution_count=1, outputs=outputs),
        ]

        return nbformat.new_notebook(cells=cells)

    def test_metadata_preprocessor(self):
        preprocessor = _RevealMetadataPreprocessor()
        nb = self.build_notebook()
        nb, _resources = preprocessor.preprocess(nb)
        cells = nb.cells

        # Make sure correct metadata tags are available on every cell.
        for cell in cells:
            assert "slide_type" in cell.metadata

        # Make sure slide end is only applied to the cells preceding slide
        # cells.
        assert not cells[1].metadata.get("slide_end", False)

        # Verify 'slide-end'
        assert cells[0].metadata["slide_end"]
        assert cells[2].metadata["slide_end"]
        assert cells[2].metadata["subslide_end"]

        assert not cells[3].metadata.get("slide_end", False)
        assert cells[3].metadata["subslide_end"]

        assert cells[-1].metadata["fragment_end"]
        assert cells[-1].metadata["subslide_end"]
        assert cells[-1].metadata["slide_end"]

    def test_slideshow_data_attributes(self):
        data = {
            "background_video": "video.mp4",
            "x><script>alert('slideshow data key')</script><x y": "",
            "x onmouseover=alert('slideshow data key') y": "",
        }
        metadata = {"slideshow": {"slide_type": "slide", "data": data}}
        nb = nbformat.new_notebook(cells=[nbformat.new_markdown_cell(source="", metadata=metadata)])

        (output, _resources) = SlidesExporter().from_notebook_node(nb)

        assert 'data-background-video="video.mp4"' in output
        assert "<script>alert('slideshow data key')</script>" not in output
        assert "onmouseover" not in output


def test_mermaid_waits_for_slide_layout():
    """A diagram on a hidden slide must be measured only after it has a layout."""
    playwright = pytest.importorskip("playwright.sync_api")
    nb = nbformat.new_notebook(
        cells=[nbformat.new_markdown_cell("```mermaid\ngraph LR\nA --> B\n```")]
    )
    exporter = SlidesExporter()
    output, _ = exporter.from_notebook_node(nb)
    doc = BeautifulSoup(output, "html.parser")
    script = doc.find("script", type="module")
    diagram = doc.select_one(".mermaid")

    # Stand in for Mermaid so the test needs no CDN or Reveal.js.
    module = """
        export default {
            initialize({startOnLoad}) {
                if (startOnLoad) this.run({nodes: document.querySelectorAll('.mermaid')});
                window.initialized = true;
            },
            async run({nodes}) {
                for (const el of nodes) el.dataset.measured = el.offsetWidth;
            }
        }
    """
    with playwright.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except playwright.Error as e:
            if "Executable doesn't exist" in str(e):
                pytest.skip("Playwright Chromium is not installed")
            raise
        page = browser.new_page()
        page.route(
            exporter.mermaid_js_url,
            lambda route: route.fulfill(
                body=module,
                content_type="text/javascript",
                headers={"Access-Control-Allow-Origin": "*"},
            ),
        )
        page.set_content(f"<section hidden>{diagram}</section>{script}")
        page.wait_for_function("window.initialized")
        assert page.locator(".mermaid").get_attribute("data-measured") is None
        page.locator("section").evaluate("section => section.hidden = false")
        page.wait_for_function("document.querySelector('.mermaid').dataset.measured > 0")
        browser.close()
