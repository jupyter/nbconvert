"""Tests for the latex preprocessor"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from nbconvert.preprocessors.latex import LatexPreprocessor

from .base import PreprocessorTestsBase


class TestLatex(PreprocessorTestsBase):
    """Contains test functions for latex.py"""

    def build_preprocessor(self):
        """Make an instance of a preprocessor"""
        preprocessor = LatexPreprocessor()
        preprocessor.enabled = True
        return preprocessor

    def test_constructor(self):
        """Can a LatexPreprocessor be constructed?"""
        self.build_preprocessor()

    def test_output(self):
        """Test the output of the LatexPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor()
        nb, res = preprocessor(nb, res)

        # Make sure the code cell wasn't modified.
        self.assertEqual(nb.cells[0].source, "$ e $")

        # Verify that the markdown cell wasn't processed.
        self.assertEqual(nb.cells[1].source, "$ e $")

    def test_highlight(self):
        """Check that highlighting style can be changed"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor()

        # Set the style to a known builtin that's not the default
        preprocessor.style = "colorful"
        nb, res = preprocessor(nb, res)
        style_defs = res["latex"]["pygments_definitions"]

        # Get the default
        from pygments.formatters import LatexFormatter  # noqa: PLC0415

        default_defs = LatexFormatter(style="default").get_style_defs()

        # Verify that the style was in fact changed
        assert style_defs != default_defs

    def test_secnumdepth_and_toc_default_unset(self):
        """By default secnumdepth and toc are None and do not add latex metadata."""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor()
        nb, _res = preprocessor(nb, res)

        assert "latex" not in nb.metadata

    def test_secnumdepth_and_toc_set_metadata(self):
        """Setting secnumdepth and toc populates nb.metadata['latex']."""
        nb = self.build_notebook()
        nb.metadata["latex"] = {"existing": "value"}
        res = self.build_resources()
        preprocessor = self.build_preprocessor()
        preprocessor.secnumdepth = 0
        preprocessor.toc = True
        nb, _res = preprocessor(nb, res)

        assert nb.metadata["latex"] == {"existing": "value", "secnumdepth": 0, "toc": True}

    def test_secnumdepth_negative_and_toc_false(self):
        """Negative secnumdepth and toc=False are stored explicitly."""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor()
        preprocessor.secnumdepth = -1
        preprocessor.toc = False
        nb, _res = preprocessor(nb, res)

        assert nb.metadata["latex"] == {"secnumdepth": -1, "toc": False}
