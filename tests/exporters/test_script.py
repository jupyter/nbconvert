"""Tests for ScriptExporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import os
import sys

from nbformat import v4

import tests
from nbconvert.exporters.script import ScriptExporter
from nbconvert.writers.files import FilesWriter

from .base import ExportersTestsBase


class TestScriptExporter(ExportersTestsBase):
    """Tests for ScriptExporter"""

    exporter_class = ScriptExporter  # type:ignore

    def test_constructor(self):
        """Construct ScriptExporter"""
        self.exporter_class()  # type:ignore

    def test_export(self):
        """ScriptExporter can export something"""
        (output, _resources) = self.exporter_class().from_filename(  # type:ignore
            self._get_notebook()
        )
        assert len(output) > 0

    def test_export_python(self):
        """delegate to custom exporter from language_info"""
        self.exporter_class()  # type:ignore

        pynb = v4.new_notebook()
        (output, _resources) = self.exporter_class().from_notebook_node(pynb)  # type:ignore
        self.assertNotIn("# coding: utf-8", output)

        pynb.metadata.language_info = {
            "name": "python",
            "mimetype": "text/x-python",
            "nbconvert_exporter": "python",
        }
        (output, _resources) = self.exporter_class().from_notebook_node(pynb)  # type:ignore
        self.assertIn("# coding: utf-8", output)

    def test_file_extension_from_metadata(self):
        """plain language_info.file_extension is used for the output"""
        nb = v4.new_notebook()
        nb.metadata.language_info = {"name": "nosuchlanguage", "file_extension": ".jl"}

        (_output, resources) = self.exporter_class().from_notebook_node(nb)  # type:ignore
        self.assertEqual(resources["output_extension"], ".jl")

    def test_file_extension_path_traversal(self):
        """language_info.file_extension cannot redirect the written file"""
        nb = v4.new_notebook()
        nb.metadata.language_info = {
            "name": "nosuchlanguage",
            # leading dot keeps the FilenameExtension trait happy
            "file_extension": "./../../pwned.py",
        }

        (output, resources) = self.exporter_class().from_notebook_node(nb)  # type:ignore
        self.assertEqual(resources["output_extension"], ".txt")

        with self.create_temp_cwd():
            os.makedirs(os.path.join("a", "b", "out"))
            dest = FilesWriter(build_directory=os.path.join("a", "b", "out")).write(
                output, resources, notebook_name="notebook"
            )
            self.assertEqual(
                os.path.dirname(os.path.realpath(dest)),
                os.path.realpath(os.path.join("a", "b", "out")),
            )

    def test_export_config_transfer(self):
        """delegate config to custom exporter from language_info"""
        nb = v4.new_notebook()
        nb.metadata.language_info = {
            "name": "python",
            "mimetype": "text/x-python",
            "nbconvert_exporter": "python",
        }

        exporter = self.exporter_class()  # type:ignore
        exporter.from_notebook_node(nb)
        assert exporter._exporters["python"] != exporter
        assert exporter._exporters["python"].config == exporter.config


def test_script_exporter_entrypoint():
    nb = v4.new_notebook()
    nb.metadata.language_info = {
        "name": "dummy",
        "mimetype": "text/x-dummy",
    }

    p = os.path.join(os.path.dirname(tests.__file__), "exporter_entrypoint")
    sys.path.insert(0, p)
    try:
        output, _ = ScriptExporter().from_notebook_node(nb)
        assert output == "dummy-script-exported"
    finally:
        sys.path.remove(p)


def test_script_export_keeps_shared_leading_indent():
    """A code cell's shared leading indent is kept in the exported script."""
    nb = v4.new_notebook()
    nb.metadata.language_info = {
        "name": "python",
        "mimetype": "text/x-python",
        "nbconvert_exporter": "python",
    }
    nb.cells = [
        v4.new_code_cell("if is_true:"),
        v4.new_code_cell("    do_stuff1()\n    do_stuff2()"),
        v4.new_code_cell("    if ready:\n        do_stuff()"),
    ]

    output, _resources = ScriptExporter().from_notebook_node(nb)

    assert "if is_true:" in output
    assert "    do_stuff1()\n    do_stuff2()" in output
    assert "    if ready:\n        do_stuff()" in output
