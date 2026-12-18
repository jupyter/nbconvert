"""Tests for PDF export"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import os
import shutil
import textwrap
from tempfile import TemporaryDirectory

from jinja2 import DictLoader
from nbformat import v4, write

from nbconvert.exporters.pdf import PDFExporter
from nbconvert.utils import _contextlib_chdir
from tests.testutils import onlyif_cmds_exist

from .base import ExportersTestsBase

# -----------------------------------------------------------------------------
# Class
# -----------------------------------------------------------------------------


class TestPDF(ExportersTestsBase):
    """Test PDF export"""

    exporter_class = PDFExporter  # type:ignore

    def test_constructor(self):
        """Can a PDFExporter be constructed?"""
        self.exporter_class()  # type:ignore

    @onlyif_cmds_exist("xelatex", "pandoc")
    def test_export(self):
        """Smoke test PDFExporter"""
        with TemporaryDirectory() as td:
            file_name = os.path.basename(self._get_notebook())
            newpath = os.path.join(td, file_name)
            shutil.copy(self._get_notebook(), newpath)
            (output, _resources) = self.exporter_class(latex_count=1).from_filename(  # type:ignore
                newpath
            )
            self.assertIsInstance(output, bytes)
            assert len(output) > 0
            # all temporary file should be cleaned up
            assert {file_name} == set(os.listdir(td))

    @onlyif_cmds_exist("xelatex")
    def test_captionless_pandoc_table(self):
        """
        Captionless pandoc tables must PDF-build with modern pandoc/longtable.

        The cell holds what pandoc >= 3.8.2.1 writes for a Markdown table, so the
        test does not depend on the installed pandoc. Without \\newcounter{none}
        in the template, xelatex fails with ``No counter 'none' defined``.
        """
        table = textwrap.dedent(
            r"""
            {\def\LTcaptype{none} % do not increment counter
            \begin{longtable}[]{@{}ll@{}}
            \toprule\noalign{}
            Name & Value \\
            \midrule\noalign{}
            \endhead
            \bottomrule\noalign{}
            \endlastfoot
            a & 1 \\
            \end{longtable}
            }
            """
        )
        nb = v4.new_notebook(cells=[v4.new_raw_cell(source=table)])
        with TemporaryDirectory() as td:
            nbfile = os.path.join(td, "captionless_table.ipynb")
            with open(nbfile, "w", encoding="utf-8") as f:
                write(nb, f, 4)
            (output, _resources) = self.exporter_class(latex_count=1).from_filename(  # type:ignore
                nbfile
            )
            self.assertIsInstance(output, bytes)
            assert len(output) > 0

    @onlyif_cmds_exist("xelatex")
    def test_template_defining_none_counter(self):
        """A template that defines the none counter itself still compiles."""
        loader = DictLoader(
            {
                "none_counter": r"""
            ((* extends 'index.tex.j2' *))

            ((* block packages *))
            ((( super() )))
            \newcounter{none}
            ((* endblock packages *))
            """
            }
        )
        exporter = self.exporter_class(  # type:ignore
            latex_count=1, extra_loaders=[loader], template_file="none_counter"
        )
        (output, _resources) = exporter.from_notebook_node(v4.new_notebook())
        assert len(output) > 0

    @onlyif_cmds_exist("xelatex")
    def test_adjacent_spaces_in_notebook_name(self):
        """Extracted images are found when the notebook name has adjacent spaces."""
        png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        output = v4.new_output("display_data", data={"image/png": png, "text/plain": "<img>"})
        nb = v4.new_notebook(cells=[v4.new_code_cell("1", outputs=[output])])
        resources = {
            "unique_key": "double  space",
            "output_files_dir": "double  space_files",
        }
        (pdf, resources) = self.exporter_class(latex_count=1).from_notebook_node(  # type:ignore
            nb, resources=resources
        )
        assert pdf.startswith(b"%PDF")
        # the caller names its own files after these, so they must be unchanged
        assert resources["unique_key"] == "double  space"
        assert resources["output_files_dir"] == "double  space_files"

    @onlyif_cmds_exist("xelatex", "pandoc")
    def test_texinputs(self):
        """
        Is TEXINPUTS set properly when we are converting
        - in the same directory, and
        - in a different directory?
        """
        with TemporaryDirectory() as td, _contextlib_chdir.chdir(td):
            os.mkdir("folder")
            file_name = os.path.basename(self._get_notebook())
            nb1 = os.path.join(td, file_name)
            nb2 = os.path.join(td, "folder", file_name)
            ex1 = self.exporter_class(latex_count=1)  # type:ignore
            ex2 = self.exporter_class(latex_count=1)  # type:ignore
            shutil.copy(self._get_notebook(), nb1)
            shutil.copy(self._get_notebook(), nb2)
            _ = ex1.from_filename(nb1)
            _ = ex2.from_filename(nb2)
            assert ex1.texinputs == os.path.abspath(".")
            assert ex2.texinputs == os.path.abspath("./folder")
