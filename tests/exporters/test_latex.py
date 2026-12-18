"""Tests for Latex exporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import os.path
import re
import textwrap
from tempfile import TemporaryDirectory

from jinja2 import DictLoader
from nbformat import v4, write
from traitlets.config import Config

from nbconvert.exporters.latex import LatexExporter
from tests.testutils import onlyif_cmds_exist

from .base import ExportersTestsBase

current_dir = os.path.dirname(__file__)


class TestLatexExporter(ExportersTestsBase):
    """Contains test functions for latex.py"""

    exporter_class = LatexExporter  # type:ignore
    should_include_raw = ["latex"]  # type:ignore

    def test_constructor(self):
        """
        Can a LatexExporter be constructed?
        """
        LatexExporter()

    @onlyif_cmds_exist("pandoc")
    def test_export(self):
        """
        Can a LatexExporter export something?
        """
        (output, _resources) = LatexExporter().from_filename(self._get_notebook())
        assert len(output) > 0

    @onlyif_cmds_exist("pandoc")
    def test_captionless_markdown_table_defines_none_counter(self):
        """
        Pandoc emits \\def\\LTcaptype{none} for captionless tables. The latex
        template must define that counter (same as pandoc's common.latex).
        """
        table = textwrap.dedent(
            """\
            | Name | Value |
            | --- | --- |
            | a | 1 |
            """
        )
        nb = v4.new_notebook(cells=[v4.new_markdown_cell(source=table)])
        (output, _resources) = LatexExporter().from_notebook_node(nb)
        assert r"\newcounter{none}" in output

    @onlyif_cmds_exist("pandoc")
    def test_export_book(self):
        """
        Can a LatexExporter export using 'report' template?
        """
        (output, _resources) = LatexExporter(template_file="report").from_filename(
            self._get_notebook()
        )
        assert len(output) > 0

    def test_graphics_alt_key_is_defined(self):
        """Pandoc image alt metadata should be accepted by the LaTeX preamble."""
        output, _resources = LatexExporter().from_notebook_node(v4.new_notebook())

        assert r"\define@key{Gin}{alt}{}" in output

    @onlyif_cmds_exist("pandoc")
    def test_very_long_cells(self):
        """
        Torture test that long cells do not cause issues
        """
        lorem_ipsum_text = textwrap.dedent(
            """\
          Lorem ipsum dolor sit amet, consectetur adipiscing elit. Donec
          dignissim, ipsum non facilisis tempus, dui felis tincidunt metus,
          nec pulvinar neque odio eget risus. Nulla nisi lectus, cursus
          suscipit interdum at, ultrices sit amet orci. Mauris facilisis
          imperdiet elit, vitae scelerisque ipsum dignissim non. Integer
          consequat malesuada neque sit amet pulvinar. Curabitur pretium
          ut turpis eget aliquet. Maecenas sagittis lacus sed lectus
          volutpat, eu adipiscing purus pulvinar. Maecenas consequat
          luctus urna, eget cursus quam mollis a. Aliquam vitae ornare
          erat, non hendrerit urna. Sed eu diam nec massa egestas pharetra
          at nec tellus. Fusce feugiat lacus quis urna sollicitudin volutpat.
          Quisque at sapien non nibh feugiat tempus ac ultricies purus.
           """
        )
        lorem_ipsum_text = lorem_ipsum_text.replace("\n", " ") + "\n\n"
        large_lorem_ipsum_text = "".join([lorem_ipsum_text] * 3000)

        notebook_name = "lorem_ipsum_long.ipynb"
        nb = v4.new_notebook(cells=[v4.new_markdown_cell(source=large_lorem_ipsum_text)])

        with TemporaryDirectory() as td:
            nbfile = os.path.join(td, notebook_name)
            with open(nbfile, "w") as f:
                write(nb, f, 4)

            (output, _resources) = LatexExporter().from_filename(nbfile)
            assert len(output) > 0

    @onlyif_cmds_exist("pandoc")
    def test_prompt_number_color(self):
        """
        Does LatexExporter properly format input and output prompts in color?
        """
        (output, _resources) = LatexExporter().from_filename(
            self._get_notebook(nb_name="prompt_numbers.ipynb")
        )

        in_regex = r"\\prompt\{In\}\{incolor\}\{(\d+|\s*)\}"
        out_regex = r"\\prompt\{Out\}\{outcolor\}\{(\d+|\s*)\}"

        ins = ["2", "10", " ", " ", "0"]
        outs = ["10"]

        assert re.findall(in_regex, output) == ins
        assert re.findall(out_regex, output) == outs

    @onlyif_cmds_exist("pandoc")
    def test_prompt_number_color_ipython(self):
        """
        Does LatexExporter properly format input and output prompts in color?

        Uses an in memory latex template to load style_ipython as the cell style.
        """
        my_loader_tplx = DictLoader(
            {
                "my_template": r"""
            ((* extends 'style_ipython.tex.j2' *))

            ((* block docclass *))
            \documentclass[11pt]{article}
            ((* endblock docclass *))
            """
            }
        )

        class MyExporter(LatexExporter):
            template_file = "my_template"

        (output, _resources) = MyExporter(extra_loaders=[my_loader_tplx]).from_filename(
            self._get_notebook(nb_name="prompt_numbers.ipynb")
        )

        in_regex = r"In \[\{\\color\{incolor\}(.*)\}\]:"
        out_regex = r"Out\[\{\\color\{outcolor\}(.*)\}\]:"

        ins = ["2", "10", " ", " ", "0"]
        outs = ["10"]

        assert re.findall(in_regex, output) == ins
        assert re.findall(out_regex, output) == outs

    @onlyif_cmds_exist("pandoc")
    def test_no_prompt_yes_input(self):
        no_prompt = {
            "TemplateExporter": {
                "exclude_input_prompt": True,
                "exclude_output_prompt": True,
            }
        }
        c_no_prompt = Config(no_prompt)

        exporter = LatexExporter(config=c_no_prompt)
        (output, _resources) = exporter.from_filename(
            self._get_notebook(nb_name="prompt_numbers.ipynb")
        )
        assert "shape" in output
        assert "evs" in output

    @onlyif_cmds_exist("pandoc", "inkscape")
    def test_svg(self):
        """
        Can a LatexExporter export when it receives raw binary strings form svg?
        """
        filename = os.path.join(current_dir, "files", "svg.ipynb")

        (output, _resources) = LatexExporter().from_filename(filename)
        assert len(output) > 0

    def test_in_memory_template_tplx(self):
        # Loads in an in memory latex template (.tplx) using jinja2.DictLoader
        # creates a class that uses this template with the template_file argument
        # converts an empty notebook using this mechanism
        my_loader_tplx = DictLoader({"my_template": "{%- extends 'index' -%}"})

        class MyExporter(LatexExporter):
            template_file = "my_template"

        exporter = MyExporter(extra_loaders=[my_loader_tplx])
        nb = v4.new_notebook()
        _out, _resources = exporter.from_notebook_node(nb)

    def test_custom_filter_highlight_code(self):
        # Overwriting filters takes place at: Exporter.from_notebook_node
        nb = v4.new_notebook()
        nb.cells.append(v4.new_code_cell("some_text"))

        def custom_highlight_code(source, language="python", metadata=None, strip_verbatim=False):
            return source + " ADDED_TEXT"

        filters = {"highlight_code": custom_highlight_code}
        (output, _resources) = LatexExporter(filters=filters).from_notebook_node(nb)
        self.assertTrue("ADDED_TEXT" in output)

    def test_secnumdepth_and_toc_defaults(self):
        """Article omits secnumdepth and toc by default; report keeps a single toc."""
        nb = v4.new_notebook()

        article_out, _ = LatexExporter().from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}" not in article_out
        assert r"\tableofcontents" not in article_out

        report_out, _ = LatexExporter(template_file="report").from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}" not in report_out
        assert report_out.count(r"\tableofcontents") == 1

    def test_secnumdepth_and_toc_via_preprocessor_config(self):
        """LatexPreprocessor.secnumdepth and toc configure article and report templates."""
        nb = v4.new_notebook()

        c = Config({"LatexPreprocessor": {"secnumdepth": 0, "toc": True}})
        article_out, _ = LatexExporter(config=c).from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}{0}" in article_out
        assert article_out.count(r"\tableofcontents") == 1

        report_out, _ = LatexExporter(template_file="report", config=c).from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}{0}" in report_out
        assert report_out.count(r"\tableofcontents") == 1

        c_no_toc = Config({"LatexPreprocessor": {"secnumdepth": -1, "toc": False}})
        report_no_toc, _ = LatexExporter(
            template_file="report", config=c_no_toc
        ).from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}{-1}" in report_no_toc
        assert r"\tableofcontents" not in report_no_toc

    def test_secnumdepth_and_toc_via_notebook_metadata(self):
        """Notebook metadata latex.secnumdepth and latex.toc work without CLI flags."""
        nb = v4.new_notebook()
        nb.metadata["latex"] = {"secnumdepth": 2, "toc": True}

        output, _ = LatexExporter().from_notebook_node(nb)
        assert r"\setcounter{secnumdepth}{2}" in output
        assert output.count(r"\tableofcontents") == 1
