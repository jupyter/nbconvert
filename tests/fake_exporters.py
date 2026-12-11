"""
Module that define a custom exporter just to test the ability to invoke
nbconvert with full qualified name
"""

from traitlets import default

from nbconvert.exporters.html import HTMLExporter
from nbconvert.exporters.notebook import NotebookExporter


class MyExporter(HTMLExporter):
    """
    My custom exporter
    """

    @default("file_extension")
    def _file_extension_default(self):
        """
        The new file extension is `.test_ext`
        """
        return ".test_ext"

    @default("template_extension")
    def _template_extension_default(self):
        return ".html.j2"


class MyNotebookExporter(NotebookExporter):
    """
    My custom notebook exporter, used to test that --inplace respects an
    explicitly chosen exporter (see jupyter/nbconvert#257).
    """

    def from_notebook_node(self, nb, resources=None, **kw):
        nb.metadata["custom_exporter"] = True
        return super().from_notebook_node(nb, resources=resources, **kw)
