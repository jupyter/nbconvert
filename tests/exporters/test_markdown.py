"""Tests for MarkdownExporter"""

# -----------------------------------------------------------------------------
# Copyright (c) 2013, the IPython Development Team.
#
# Distributed under the terms of the Modified BSD License.
#
# The full license is in the file COPYING.txt, distributed with this software.
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------

from nbformat import v4

from nbconvert.exporters.markdown import MarkdownExporter

from .base import ExportersTestsBase

# -----------------------------------------------------------------------------
# Class
# -----------------------------------------------------------------------------


class TestMarkdownExporter(ExportersTestsBase):
    """Tests for MarkdownExporter"""

    exporter_class = MarkdownExporter  # type:ignore
    should_include_raw = ["markdown", "html"]  # type:ignore

    def test_constructor(self):
        """
        Can a MarkdownExporter be constructed?
        """
        MarkdownExporter()

    def test_export(self):
        """
        Can a MarkdownExporter export something?
        """
        (output, _resources) = MarkdownExporter().from_filename(self._get_notebook())
        assert len(output) > 0

    def test_code_fence_preserves_literal_backtick_lines(self):
        cases = [
            ('example = "```"', 3),
            ('example = """\n```\nexample text\n```\n"""', 4),
            ('example = """\n```\n ```` \n"""', 5),
        ]
        for source, length in cases:
            with self.subTest(source=source):
                nb = v4.new_notebook(
                    metadata={"language_info": {"name": "python"}},
                    cells=[v4.new_code_cell(source)],
                )
                output, _ = MarkdownExporter().from_notebook_node(nb)
                fence = "`" * length
                assert output.strip() == f"{fence}python\n{source}\n{fence}"
