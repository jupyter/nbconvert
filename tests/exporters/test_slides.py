"""Tests for SlidesExporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from pathlib import Path
from urllib.parse import quote

import pytest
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

    def test_mermaid_measures_hidden_slides(self):
        playwright = pytest.importorskip("playwright.sync_api")
        # Record the width Mermaid would see without fetching the library.
        renderer = """
        function draw(nodes) {
          for (const node of nodes) node.dataset.width = node.getBoundingClientRect().width;
        }
        export default {
          initialize({startOnLoad}) {
            if (startOnLoad) addEventListener("load", () => draw(document.querySelectorAll(".mermaid")));
          },
          run({nodes}) { draw(nodes); }
        };
        """
        source = (
            "<style>.slides section { display: none }</style>\n\n"
            "```mermaid\nflowchart LR\n A --> B\n```\n\n"
            '<pre class="mermaid">flowchart LR\n C --> D</pre>'
        )
        notebook = nbformat.new_notebook(cells=[nbformat.new_markdown_cell(source)])
        exporter = SlidesExporter(mermaid_js_url="data:text/javascript," + quote(renderer))
        output, _ = exporter.from_notebook_node(notebook)
        with playwright.sync_playwright() as pw:
            executable = Path(pw.chromium.executable_path)
            if not executable.is_file():
                pytest.skip("Chromium is not installed")
            browser = pw.chromium.launch(executable_path=executable)
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            page.set_content(output)
            diagrams = page.locator("section .mermaid[data-width]")
            diagrams.nth(1).wait_for(state="attached", timeout=5000)
            widths = diagrams.evaluate_all(
                "(nodes) => nodes.map(node => Number(node.dataset.width))"
            )
            assert len(widths) == 2
            assert all(width > 0 for width in widths)
            browser.close()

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
