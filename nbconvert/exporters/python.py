"""Python script Exporter class"""

# Copyright (c) Jupyter Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import default

from .templateexporter import TemplateExporter


class PythonExporter(TemplateExporter):
    """
    Exports a Python code file.
    Note that the file produced will have a shebang of '#!/usr/bin/env python'
    regardless of the actual python version used in the notebook.

    Parameters
    ----------
    config : ``traitlets.config.Config``, optional
        Configuration for the exporter.

    Examples
    --------
    Omit Markdown cells when exporting a notebook to Python:

    >>> from nbconvert import PythonExporter
    >>> from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
    >>> from traitlets.config import Config
    >>> config = Config()
    >>> config.TemplateExporter.exclude_markdown = True
    >>> notebook = new_notebook(cells=[
    ...     new_markdown_cell("A note about the code."),
    ...     new_code_cell("print(42)"),
    ... ])
    >>> source, _ = PythonExporter(config=config).from_notebook_node(notebook)
    >>> "print(42)" in source
    True
    >>> "A note about the code." in source
    False
    """

    @default("file_extension")
    def _file_extension_default(self):
        return ".py"

    @default("template_name")
    def _template_name_default(self):
        return "python"

    output_mimetype = "text/x-python"
