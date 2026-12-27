"""Tests for the qtpdf preprocessor"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import os
import stat
import sys
import tempfile
from pathlib import Path

import pytest

from nbconvert.exporters.qt_screenshot import QT_INSTALLED
from nbconvert.exporters.qtpdf import QtPDFExporter

from .base import ExportersTestsBase


def test_rendered_file_is_not_written_to_the_shared_temp_dir(monkeypatch):
    """Qt must not be handed a path other local users can create first."""
    seen = {}

    class FakeScreenshot:
        data = b""

        def capture(self, url, output_file, paginate):
            seen["page"] = url.removeprefix("file://")
            seen["output_file"] = output_file
            seen["mode"] = stat.S_IMODE(os.stat(os.path.dirname(output_file)).st_mode)
            with open(output_file, "wb") as f:
                f.write(b"%PDF-1.4 ")

    exporter = QtPDFExporter()
    monkeypatch.setattr(exporter, "_check_launch_reqs", lambda: FakeScreenshot)
    assert exporter._run_pyqtwebengine("<html></html>") == b"%PDF-1.4 "

    output_dir = Path(seen["output_file"]).parent
    assert output_dir != Path(tempfile.gettempdir())
    assert output_dir == Path(seen["page"]).parent
    if os.name == "posix":
        assert seen["mode"] == 0o700
    assert not output_dir.exists()


@pytest.mark.skipif(not QT_INSTALLED, reason="PyQtWebEngine not installed")
class TestQtPDFExporter(ExportersTestsBase):
    """Contains test functions for qtpdf.py"""

    exporter_class = QtPDFExporter  # type:ignore

    # https://github.com/jupyter/nbconvert/issues/2346
    # Drop this skip when the Qt PDF export works on Windows again.
    @pytest.mark.skipif(sys.platform == "win32", reason="Qt WebEngine hangs on Windows")
    def test_export(self):
        """
        Can a TemplateExporter export something?
        """
        (output, _resources) = QtPDFExporter().from_filename(self._get_notebook())
        assert len(output) > 0
