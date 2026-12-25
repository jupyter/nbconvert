"""
Module with tests for the clearmetadata preprocessor.
"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from nbconvert.preprocessors.clearmetadata import ClearMetadataPreprocessor

from .base import PreprocessorTestsBase


class TestClearMetadata(PreprocessorTestsBase):
    """Contains test functions for clearmetadata.py"""

    def build_notebook(self):
        notebook = super().build_notebook()
        notebook.metadata = {
            "language_info": {"name": "python", "version": "3.6.7"},
            "kernelspec": {"language": "python", "name": "python3"},
        }
        # Add a test field to the first cell
        if "metadata" not in notebook.cells[0]:
            notebook.cells[0].metadata = {}
        notebook.cells[0].metadata["test_field"] = "test_value"
        notebook.cells[0].metadata["test_nested"] = {"test_keep": "keep", "test_filtered": "filter"}
        notebook.cells[0].metadata["executeTime"] = {
            "end_time": "09:31:50",
            "start_time": "09:31:49",
        }
        return notebook

    def build_preprocessor(self, **kwargs):
        """Make an instance of a preprocessor"""
        preprocessor = ClearMetadataPreprocessor(**kwargs)
        preprocessor.enabled = True
        return preprocessor

    def test_constructor(self):
        """Can a ClearMetadataPreprocessor be constructed?"""
        self.build_preprocessor()

    def test_default_output(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor()
        nb, res = preprocessor(nb, res)

        assert not nb.cells[0].metadata
        # By default we only preserve the language name
        assert nb.metadata == {"language_info": {"name": "python"}}

    def test_cell_only(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(clear_notebook_metadata=False)
        nb, res = preprocessor(nb, res)

        assert not nb.cells[0].metadata
        assert nb.metadata

    def test_notebook_only(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            clear_cell_metadata=False, preserve_nb_metadata_mask=set()
        )
        nb, res = preprocessor(nb, res)

        assert nb.cells[0].metadata
        assert not nb.metadata

    def test_selective_cell_metadata(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_cell_metadata_mask=["test_field"], preserve_nb_metadata_mask=set()
        )
        nb, res = preprocessor(nb, res)

        assert nb.cells[0].metadata == {"test_field": "test_value"}
        assert not nb.metadata

    def test_selective_cell_tuple_metadata(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        # Ensure that a tuple length 1 works as well as a string key
        preprocessor = self.build_preprocessor(
            preserve_cell_metadata_mask=[("test_field",)], preserve_nb_metadata_mask=set()
        )
        nb, res = preprocessor(nb, res)

        assert nb.cells[0].metadata == {"test_field": "test_value"}
        assert not nb.metadata

    def test_nested_cell_metadata(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_cell_metadata_mask=[("test_nested", "test_keep")],
            preserve_nb_metadata_mask=set(),
        )
        nb, res = preprocessor(nb, res)

        assert nb.cells[0].metadata == {"test_nested": {"test_keep": "keep"}}
        assert not nb.metadata

    def test_nested_cell_tuple_metadata(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        # Ensure that a tuple length 1 works as well as a string key
        preprocessor = self.build_preprocessor(
            preserve_cell_metadata_mask=[("test_nested", ("test_keep",))],
            preserve_nb_metadata_mask=set(),
        )
        nb, res = preprocessor(nb, res)

        assert nb.cells[0].metadata == {"test_nested": {"test_keep": "keep"}}
        assert not nb.metadata

    def test_selective_notebook_metadata(self):
        """Test the output of the ClearMetadataPreprocessor"""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(preserve_nb_metadata_mask=["kernelspec"])
        nb, res = preprocessor(nb, res)

        assert not nb.cells[0].metadata
        assert nb.metadata == {"kernelspec": {"language": "python", "name": "python3"}}

    def test_nested_sibling_metadata(self):
        """Multiple sibling nested keys under the same parent are all preserved."""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_nb_metadata_mask=[
                ("language_info", "name"),
                ("language_info", "version"),
            ],
            preserve_cell_metadata_mask=[
                ("executeTime", "start_time"),
                ("executeTime", "end_time"),
            ],
        )
        nb, res = preprocessor(nb, res)

        assert nb.metadata == {"language_info": {"name": "python", "version": "3.6.7"}}
        assert nb.cells[0].metadata == {
            "executeTime": {"start_time": "09:31:49", "end_time": "09:31:50"}
        }

    def test_deeply_nested_metadata(self):
        """3+-level masks strip sibling keys at every level and do not leak keys."""
        nb = self.build_notebook()
        nb.metadata["deep"] = {
            "nested": {"keep": 1, "keep2": 2, "drop": 3},
            "keep": 999,
            "other": 4,
        }
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_nb_metadata_mask=[("deep", "nested", "keep")],
        )
        nb, res = preprocessor(nb, res)

        assert nb.metadata == {"deep": {"nested": {"keep": 1}}}

    def test_deeply_nested_sibling_metadata(self):
        """Multiple 3-level and mixed-depth masks sharing prefixes are preserved."""
        nb = self.build_notebook()
        nb.metadata["deep"] = {
            "nested": {"keep": 1, "keep2": 2, "drop": 3},
            "other": 4,
            "drop_mid": 5,
        }
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_nb_metadata_mask=[
                ("deep", "nested", "keep"),
                ("deep", "nested", "keep2"),
                ("deep", "other"),
            ],
        )
        nb, res = preprocessor(nb, res)

        assert nb.metadata == {
            "deep": {"nested": {"keep": 1, "keep2": 2}, "other": 4},
        }

    def test_whole_and_nested_mask_combined(self):
        """A whole-key mask takes precedence over a nested mask for the same parent."""
        nb = self.build_notebook()
        res = self.build_resources()
        preprocessor = self.build_preprocessor(
            preserve_nb_metadata_mask=["language_info", ("language_info", "name")],
            preserve_cell_metadata_mask=[("test_nested",), ("test_nested", "test_keep")],
        )
        nb, res = preprocessor(nb, res)

        assert nb.metadata == {"language_info": {"name": "python", "version": "3.6.7"}}
        assert nb.cells[0].metadata == {
            "test_nested": {"test_keep": "keep", "test_filtered": "filter"}
        }
