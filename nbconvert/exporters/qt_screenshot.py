"""A qt screenshot exporter."""

import os
import sys
import weakref

try:
    from PyQt5 import QtCore  # type:ignore[import-not-found]
    from PyQt5.QtGui import QPageLayout, QPageSize  # type:ignore[import-not-found]
    from PyQt5.QtWebEngineWidgets import (  # type:ignore[import-not-found]
        QWebEnginePage,
        QWebEngineSettings,
        QWebEngineView,
    )
    from PyQt5.QtWidgets import QApplication  # type:ignore[import-not-found]

    QT_INSTALLED = True
except ModuleNotFoundError:
    QT_INSTALLED = False


if QT_INSTALLED:
    # QtWebEngine expects a valid program name in the application arguments.
    # Do not pass nbconvert CLI options to Qt; retain the argument list for its lifetime.
    _APP_ARGS = [sys.argv[0] if sys.argv and sys.argv[0] else "nbconvert"]
    APP = QApplication.instance() or QApplication(_APP_ARGS)

    class QtScreenshot(QWebEngineView):  # type:ignore[misc]
        """A qt screenshot exporter."""

        data: bytes
        _error: Exception | None
        _capture_token: object
        _finished: bool
        _loaded: bool
        _rendering: bool

        def __init__(self):
            """Initialize the exporter."""
            super().__init__()
            self.app = APP
            self._replace_page_on_capture = False

        def capture(self, url, output_file, paginate, timeout=120):
            """Capture the screenshot within the given timeout in seconds."""
            if self._replace_page_on_capture:
                # The previous navigation may still have queued signals.
                self.setPage(QWebEnginePage(self))
                self._replace_page_on_capture = False
            page = self.page()
            self.output_file = output_file
            self.paginate = paginate
            self._reset_capture_state()
            self._loop = QtCore.QEventLoop(self)

            if output_file.endswith(".pdf"):
                self.export = self.export_pdf
            elif output_file.endswith(".png"):
                self.export = self.export_png
            else:
                msg = f"Export file extension not supported: {output_file}"
                raise RuntimeError(msg)

            self.export_timer = QtCore.QTimer(self)
            self.export_timer.setSingleShot(True)
            self.export_timer.setInterval(1000)
            self.export_timer.timeout.connect(self._export_once)

            # Set a separate deadline that page size changes cannot postpone.
            self._deadline = QtCore.QTimer(self)
            self._deadline.setSingleShot(True)
            self._deadline.setTimerType(QtCore.Qt.PreciseTimer)
            self._deadline.timeout.connect(lambda: self._timed_out(timeout))

            page.loadFinished.connect(self._load_finished)
            page.contentsSizeChanged.connect(self.on_loaded)
            page.renderProcessTerminated.connect(self._render_terminated)

            # Create hidden view without scrollbars.
            self.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
            page.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
            try:
                self._deadline.start(timeout * 1000)
                self.load(QtCore.QUrl(url))
                if not self._finished:
                    self.show()
                    self._loop.exec()
            finally:
                self._finished = True
                self.export_timer.stop()
                self._deadline.stop()
                page.loadFinished.disconnect(self._load_finished)
                page.contentsSizeChanged.disconnect(self.on_loaded)
                page.renderProcessTerminated.disconnect(self._render_terminated)
                self._deadline.timeout.disconnect()
                self.export_timer.timeout.disconnect()
                self.export_timer.deleteLater()
                self._deadline.deleteLater()
                self._loop.deleteLater()
                self.hide()
                if self._error is not None and not self._rendering:
                    self._replace_page_on_capture = True
                    self.stop()

            if self._error is not None:
                raise self._error

        def _reset_capture_state(self) -> None:
            self.data = b""
            self._error = None
            self._capture_token = object()
            self._finished = False
            self._loaded = False
            self._rendering = False

        def _finish(self, error: Exception | None = None) -> None:
            if self._finished:
                return
            self._finished = True
            self._error = error
            self.export_timer.stop()
            self._deadline.stop()
            self._loop.quit()

        def _timed_out(self, timeout: int) -> None:
            if self._rendering:
                stage = "rendering the output"
            elif self._loaded:
                stage = "waiting for the page size to settle"
            else:
                stage = "loading the page"
            msg = f"Qt export timed out after {timeout} seconds while {stage}."
            self._finish(TimeoutError(msg))

        def _load_finished(self, success: bool) -> None:
            if self._finished or self._rendering:
                return
            if not success:
                self._finish(RuntimeError("Qt could not load the HTML page."))
                return
            self._loaded = True
            self.on_loaded()

        def _render_terminated(self, status, exit_code) -> None:
            msg = f"Qt render process terminated (exit code {exit_code})."
            self._finish(RuntimeError(msg))

        def on_loaded(self, *_args: QtCore.QSizeF) -> None:
            """WebEngine can report a loaded page before computing its size."""
            if not self._loaded or self._rendering or self._finished:
                return
            self.size = self.page().contentsSize().toSize()
            if self.size.isEmpty():
                self.export_timer.stop()
                return
            self.resize(self.size)
            self.export_timer.start()

        def _export_once(self) -> None:
            if self._finished or self._rendering:
                return
            self._rendering = True
            try:
                self.export()
            except Exception as error:
                # Propagate Python errors from Qt slots to the caller.
                self._finish(error)

        def _pdf_finished(self, data) -> None:
            if self._finished or not self._rendering:
                return
            self.data = bytes(data)
            if self.data:
                self._finish()
            else:
                self._finish(RuntimeError("Qt could not print the page to PDF."))

        def export_pdf(self):
            """Export to pdf."""
            if self.paginate:
                page_size = QPageSize(QPageSize.A4)
                page_layout = QPageLayout(page_size, QPageLayout.Portrait, QtCore.QMarginsF())
            else:
                factor = 0.75
                page_size = QPageSize(
                    QtCore.QSizeF(self.size.width() * factor, self.size.height() * factor),
                    QPageSize.Point,
                )
                page_layout = QPageLayout(page_size, QPageLayout.Portrait, QtCore.QMarginsF())

            # A delayed print must not create a file after capture has timed out.
            capture_token = self._capture_token
            view_ref = weakref.ref(self)

            def finished(data):
                view = view_ref()
                if view is not None and view._capture_token is capture_token:
                    view._pdf_finished(data)

            self.page().printToPdf(finished, pageLayout=page_layout)

        def export_png(self):
            """Export to png."""
            if not self.grab().save(self.output_file, "PNG"):
                msg = "Qt could not save the page to PNG."
                raise RuntimeError(msg)
            self.get_data()
            if not self.data:
                msg = "Qt PNG export produced no output."
                raise RuntimeError(msg)
            self._finish()

        def get_data(self):
            """Get output data."""
            if os.path.exists(self.output_file):
                with open(self.output_file, "rb") as f:
                    self.data = f.read()
                os.unlink(self.output_file)
