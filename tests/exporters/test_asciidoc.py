"""Tests for ASCIIDocExporter`"""

# -----------------------------------------------------------------------------
# Copyright (c) 2016, the IPython Development Team.
#
# Distributed under the terms of the Modified BSD License.
#
# The full license is in the file COPYING.txt, distributed with this software.
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------

import re

from nbformat import v4
from traitlets.config import Config

from nbconvert.exporters.asciidoc import ASCIIDocExporter
from tests.testutils import onlyif_cmds_exist

from .base import ExportersTestsBase

# -----------------------------------------------------------------------------
# Class
# -----------------------------------------------------------------------------
in_regex = r"In\[(.*)\]:"
out_regex = r"Out\[(.*)\]:"


class TestASCIIDocExporter(ExportersTestsBase):
    """Tests for ASCIIDocExporter"""

    exporter_class = ASCIIDocExporter  # type:ignore

    def test_constructor(self):
        """
        Can a ASCIIDocExporter be constructed?
        """
        ASCIIDocExporter()

    @onlyif_cmds_exist("pandoc")
    def test_export(self):
        """
        Can a ASCIIDocExporter export something?
        """
        (output, _resources) = ASCIIDocExporter().from_filename(self._get_notebook())
        assert len(output) > 0

        assert re.findall(in_regex, output)
        assert re.findall(out_regex, output)

        # Assert that the Markdown header from our test notebook made it into the output.
        # This can fail when nbconvert invokes pandoc incorrectly, as in issue #2017.
        assert "== NumPy and Matplotlib examples" in output

    @onlyif_cmds_exist("pandoc")
    def test_export_no_prompt(self):
        """
        Can a ASCIIDocExporter export something without prompts?
        """
        no_prompt = {
            "TemplateExporter": {
                "exclude_input_prompt": True,
                "exclude_output_prompt": True,
            }
        }
        c_no_prompt = Config(no_prompt)
        exporter = ASCIIDocExporter(config=c_no_prompt)
        (output, _resources) = exporter.from_filename(
            self._get_notebook(nb_name="prompt_numbers.ipynb")
        )

        assert not re.findall(in_regex, output)
        assert not re.findall(out_regex, output)

    def test_image_outputs(self):
        """Images should be AsciiDoc blocks outside a literal listing."""
        exporter = ASCIIDocExporter(exclude_input=True)
        for mime, content in (
            ("image/png", "AAAA"),
            ("image/jpeg", "AAAA"),
            ("image/svg+xml", "<svg/>"),
        ):
            with self.subTest(mime=mime):
                image = v4.new_output("display_data", data={mime: content, "text/plain": "Figure"})
                nb = v4.new_notebook(cells=[v4.new_code_cell(outputs=[image])])
                body, resources = exporter.from_notebook_node(nb)
                (filename,) = resources["outputs"]
                assert f"\n\nimage::{filename}[]\n" in body
                assert "----" not in body

    def test_image_between_text_outputs(self):
        """Keep surrounding text in listings, including when it has no final newline."""
        outputs = [
            v4.new_output("stream", text="before"),
            v4.new_output("execute_result", data={"image/png": "AAAA"}),
            v4.new_output("display_data", data={"image/svg+xml": "<svg/>"}),
            v4.new_output("stream", text="after"),
        ]
        nb = v4.new_notebook(cells=[v4.new_code_cell(outputs=outputs)])
        body, _ = ASCIIDocExporter(exclude_input=True).from_notebook_node(
            nb, resources={"output_files_dir": "my plots"}
        )
        before, after = body.split("image::my%20plots/output_0_1.png[]")
        assert "image::my%20plots/output_0_2.svg[]" in after
        assert body.count("----") == 4
        assert "----\nbefore\n----" in before
        assert "----\nafter\n----" in after

    def test_text_preferred_over_image(self):
        """An extracted image need not be the selected representation."""
        config = Config({"NbConvertBase": {"display_data_priority": ["text/plain", "image/png"]}})
        outputs = [
            v4.new_output("stream", text="before"),
            v4.new_output("display_data", data={"image/png": "AAAA", "text/plain": "Figure"}),
        ]
        nb = v4.new_notebook(cells=[v4.new_code_cell(outputs=outputs)])
        exporter = ASCIIDocExporter(config=config, exclude_input=True, exclude_output_prompt=True)
        body, _ = exporter.from_notebook_node(nb)
        assert body.strip() == "----\nbefore\nFigure\n----"
