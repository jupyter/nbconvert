"""Export to PDF via a headless browser"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import Bool, CaselessStrEnum, default

from .web_exporter import PLAYWRIGHT_INSTALLED, WebExporter  # noqa: F401

# NOTE: reexport PLAYWRIGHT_INSTALLED from web_exporter for backwards compatibility


# Not a WebHTMLExporter subclass: traitlets would move its CLI flag config to this class.
class WebPDFExporter(WebExporter):
    """Writer designed to write to PDF files.

    This inherits from :class:`WebExporter`. It creates the HTML using the
    template machinery, and then run playwright to create a pdf.
    """

    export_from_notebook = "PDF via HTML"
    _media_type = "print"
    _output_format = "PDF"

    paginate = Bool(
        True,
        help="""
        Split generated notebook into multiple pages.

        If False, a PDF with one long page will be generated.

        Set to True to match behavior of LaTeX based PDF generator
        """,
    ).tag(config=True)

    paper_format = CaselessStrEnum(
        values=["Letter", "Legal", "Tabloid", "Ledger", "A0", "A1", "A2", "A3", "A4", "A5", "A6"],
        default_value=None,
        allow_none=True,
        help="""Paper format for paginated PDFs. If unset, Playwright uses Letter.
        Ignored when paginate is False.""",
    ).tag(config=True)

    @default("file_extension")
    def _file_extension_default(self):
        return ".pdf"

    @default("template_extension")
    def _template_extension_default(self):
        # NOTE: we use .html.j2 so that the HTMLExporter can find the template
        return ".html.j2"

    @default("template_name")
    def _template_name_default(self):
        return "webpdf"

    def run_playwright(self, html, _postprocess=None):
        """Run playwright."""

        async def _pdf_postprocess(page):
            """Post-process the PDF output."""
            pdf_params: dict[str, bool | str] = {"print_background": True}
            if not self.paginate:
                # The template's @page margin would push the end of the page onto a second page.
                await page.add_style_tag(content="@page { margin: 0 }")
                # Floating point precision errors cause the printed
                # PDF from spilling over a new page by a pixel fraction.
                dimensions = await page.evaluate(
                    """() => {
                    const rect = document.documentElement.getBoundingClientRect();
                    return {
                    width: Math.ceil(rect.width) + 1,
                    height: Math.ceil(rect.height) + 1,
                    }
                }"""
                )
                width = dimensions["width"]
                height = dimensions["height"]
                # 200 inches is the maximum size for Adobe Acrobat Reader; an inch is 96 CSS pixels.
                pdf_params.update(
                    {
                        "width": f"{min(width, 200 * 96)}px",
                        "height": f"{min(height, 200 * 96)}px",
                    }
                )
            elif self.paper_format is not None:
                pdf_params["format"] = self.paper_format
            return await page.pdf(**pdf_params)

        return super().run_playwright(html, _postprocess=_postprocess or _pdf_postprocess)
