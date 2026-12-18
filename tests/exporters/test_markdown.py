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

import os
from base64 import b64encode

import pytest
from nbformat import v4, validate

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


@pytest.mark.parametrize("empty_first", [True, False])
def test_export_skips_attachments_with_empty_mime_bundles(empty_first):
    items = [
        ("present.png", {"image/png": b64encode(b"image data").decode("ascii")}),
        ("empty.png", {}),
    ]
    if empty_first:
        items.reverse()

    cell = v4.new_markdown_cell(
        "![present](attachment:present.png) ![empty](attachment:empty.png)",
        attachments=dict(items),
    )
    nb = v4.new_notebook(cells=[cell])
    validate(nb)

    output, resources = MarkdownExporter().from_notebook_node(nb)

    present = os.path.join(resources["output_files_dir"], "present.png")
    assert resources["outputs"] == {present: b"image data"}
    assert "![present](attachment:" not in output
    assert "![empty](attachment:empty.png)" in output
