"""A qt exporter."""

import os
import sys
import tempfile
import time

from traitlets import default

from .html import HTMLExporter


class QtExporter(HTMLExporter):
    """A qt exporter."""

    paginate = None
    format = ""

    @default("file_extension")
    def _file_extension_default(self):
        return ".html"

    def _check_launch_reqs(self):
        if sys.platform.startswith("win") and self.format == "png":
            msg = "Exporting to PNG using Qt is currently not supported on Windows."
            raise RuntimeError(msg)
        from .qt_screenshot import QT_INSTALLED  # noqa: PLC0415

        if not QT_INSTALLED:
            msg = (
                f"PyQtWebEngine is not installed to support Qt {self.format.upper()} conversion. "
                f"Please install `nbconvert[qt{self.format}]` to enable."
            )
            raise RuntimeError(msg)
        from .qt_screenshot import QtScreenshot  # noqa: PLC0415

        return QtScreenshot

    def _run_pyqtwebengine(self, html):
        # Qt writes the rendered file itself, without O_EXCL, so it must not sit on a
        # name another local user can guess: keep the page and the output together in
        # a directory only this user can write to.
        with tempfile.TemporaryDirectory() as tmpdir:
            page = os.path.join(tmpdir, "notebook.html")
            filename = os.path.join(tmpdir, f"notebook.{self.format}")
            with open(page, "wb") as f:
                f.write(html.encode("utf-8"))

            QtScreenshot = self._check_launch_reqs()
            s = QtScreenshot()
            s.capture(f"file://{page}", filename, self.paginate)

            # Prefer Qt's in-memory bytes, but fall back to reading the file on disk
            data = getattr(s, "data", b"")

            if (not data) and os.path.exists(filename):
                deadline = time.time() + 5.0
                while time.time() < deadline:
                    try:
                        if os.path.getsize(filename) > 0:
                            break
                    except OSError:
                        pass
                    time.sleep(0.05)

                if os.path.exists(filename) and os.path.getsize(filename) > 0:
                    with open(filename, "rb") as f:
                        data = f.read()

        return data

    def from_notebook_node(self, nb, resources=None, **kw):
        """Convert from notebook node."""
        self._check_launch_reqs()
        html, resources = super().from_notebook_node(nb, resources=resources, **kw)

        self.log.info("Building %s", self.format.upper())
        data = self._run_pyqtwebengine(html)
        self.log.info("%s successfully created", self.format.upper())

        # convert output extension
        # the writer above required it to be html
        resources["output_extension"] = f".{self.format}"

        return data, resources
