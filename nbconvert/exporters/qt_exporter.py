"""A qt exporter."""

import os
import sys
import tempfile
import time
from pathlib import Path

from traitlets import Int, default

from .html import HTMLExporter


class QtExporter(HTMLExporter):
    """A qt exporter."""

    paginate = None
    format = ""

    timeout = Int(
        120,
        min=1,
        max=2_147_483,
        help="Maximum time in seconds for Qt to load and render the notebook.",
    ).tag(config=True)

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
        ext = ".html"
        temp_file = tempfile.NamedTemporaryFile(  # noqa: SIM115
            suffix=ext, delete=False
        )
        filename = f"{temp_file.name[: -len(ext)]}.{self.format}"
        try:
            with temp_file:
                temp_file.write(html.encode("utf-8"))
            QtScreenshot = self._check_launch_reqs()
            s = QtScreenshot()
            s.capture(Path(temp_file.name).as_uri(), filename, self.paginate, self.timeout)

            # Prefer Qt's in-memory bytes, but fall back to reading the file on disk.
            data = getattr(s, "data", b"")
            if (not data) and os.path.exists(filename):
                deadline = time.monotonic() + 5.0
                while time.monotonic() < deadline:
                    try:
                        if os.path.getsize(filename) > 0:
                            break
                    except OSError:
                        pass
                    time.sleep(0.05)

                if os.path.exists(filename) and os.path.getsize(filename) > 0:
                    with open(filename, "rb") as f:
                        data = f.read()

            if not data:
                msg = f"Qt {self.format.upper()} export produced no output."
                raise RuntimeError(msg)
            return data
        finally:
            # Keep a cleanup error from masking the original export error.
            for path in (temp_file.name, filename):
                try:
                    os.unlink(path)
                except FileNotFoundError:
                    pass
                except OSError as error:
                    self.log.warning(
                        "Could not remove Qt export temporary file %s: %s", path, error
                    )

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
