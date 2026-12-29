"""Tests for the bounded Qt export lifecycle."""

import tempfile
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest
from traitlets import TraitError

from nbconvert.exporters import qt_screenshot
from nbconvert.exporters.qtpdf import QtPDFExporter


@pytest.fixture
def screenshot(monkeypatch):
    if not qt_screenshot.QT_INSTALLED:
        pytest.skip("PyQtWebEngine not installed")
    # Exercise the actual capture lifecycle with real Qt signals, event loops
    # and timers, without starting Chromium or modifying SIP-owned methods.
    # Native rendering is covered separately by the Qt PDF/PNG exporter tests.
    core = qt_screenshot.QtCore
    implementation = qt_screenshot.QtScreenshot

    class Page(core.QObject):
        loadFinished = core.pyqtSignal(bool)
        contentsSizeChanged = core.pyqtSignal(core.QSizeF)
        renderProcessTerminated = core.pyqtSignal(int, int)
        CrashedTerminationStatus = qt_screenshot.QWebEnginePage.CrashedTerminationStatus

        def __init__(self, parent=None):
            super().__init__(parent)
            self.settings = Mock()
            self.printToPdf = Mock()

        def contentsSize(self):
            return core.QSizeF(640, 480)

    class View(core.QObject):
        # Bind the production methods rather than replicating the state machine.
        capture = implementation.capture
        _reset_capture_state = implementation._reset_capture_state
        _finish = implementation._finish
        _timed_out = implementation._timed_out
        _load_finished = implementation._load_finished
        _render_terminated = implementation._render_terminated
        on_loaded = implementation.on_loaded
        _export_once = implementation._export_once
        _pdf_finished = implementation._pdf_finished
        export_pdf = implementation.export_pdf
        export_png = implementation.export_png
        get_data = implementation.get_data

        def __init__(self):
            super().__init__()
            self._replace_page_on_capture = False
            self._page = Page(self)
            self.load = Mock()
            self.show = Mock()
            self.hide = Mock()
            self.stop = Mock()
            self.resize = Mock()
            self.grab = Mock()
            self.setAttribute = Mock()

        def page(self):
            return self._page

        def setPage(self, page):
            self._page = page

    monkeypatch.setattr(qt_screenshot, "QWebEnginePage", Page)
    return View()


@pytest.mark.parametrize(
    ("load_result", "error", "message"),
    [
        (None, TimeoutError, "loading the page"),
        (False, RuntimeError, "could not load"),
        (True, TimeoutError, "rendering the output"),
    ],
)
def test_capture_missing_or_failed_signal(
    screenshot, tmp_path, monkeypatch, load_result, error, message
):
    """Missing load/PDF signals and explicit load failure must not hang."""

    def load(_url):
        if load_result is not None:
            qt_screenshot.QtCore.QTimer.singleShot(
                0, lambda: screenshot.page().loadFinished.emit(load_result)
            )

    monkeypatch.setattr(screenshot, "load", load)
    monkeypatch.setattr(screenshot, "export_pdf", lambda: None)

    with pytest.raises(error, match=message):
        screenshot.capture("about:blank", str(tmp_path / "capture.pdf"), True, timeout=3)

    assert not screenshot.export_timer.isActive()
    assert not screenshot._deadline.isActive()
    assert not (tmp_path / "capture.pdf").exists()


@pytest.mark.parametrize("success", [True, False])
def test_capture_pdf_completion(screenshot, tmp_path, monkeypatch, success):
    """Qt's completion status is honored; size changes cannot start a second print."""
    output = tmp_path / "capture.pdf"
    calls = []
    size = qt_screenshot.QtCore.QSizeF()
    monkeypatch.setattr(screenshot.page(), "contentsSize", lambda: size)

    def load(_url):
        screenshot.page().loadFinished.emit(True)

        def ready():
            size.setWidth(640)
            size.setHeight(480)
            screenshot.page().contentsSizeChanged.emit(size)

        qt_screenshot.QtCore.QTimer.singleShot(50, ready)

    def print_pdf(callback, pageLayout):
        assert pageLayout.isValid()
        assert screenshot.size.width() == 640
        assert screenshot.size.height() == 480
        calls.append(1)
        screenshot.page().contentsSizeChanged.emit(qt_screenshot.QtCore.QSizeF(20, 30))
        qt_screenshot.QtCore.QTimer.singleShot(
            1300, lambda: callback(b"%PDF-test" if success else b"")
        )

    monkeypatch.setattr(screenshot, "load", load)
    monkeypatch.setattr(screenshot.page(), "printToPdf", print_pdf)

    if success:
        screenshot.capture("about:blank", str(output), True, timeout=5)
        assert screenshot.data == b"%PDF-test"
        assert not output.exists()
    else:
        with pytest.raises(RuntimeError, match="could not print"):
            screenshot.capture("about:blank", str(output), True, timeout=5)

    assert calls == [1]


def test_capture_continuously_changing_size(screenshot, tmp_path, monkeypatch):
    """Repeated size changes cannot postpone the overall deadline."""
    timer = qt_screenshot.QtCore.QTimer(screenshot)
    timer.setInterval(100)
    timer.timeout.connect(
        lambda: screenshot.page().contentsSizeChanged.emit(qt_screenshot.QtCore.QSizeF(20, 30))
    )
    calls = []

    def load(_url):
        screenshot.page().loadFinished.emit(True)
        timer.start()

    monkeypatch.setattr(screenshot, "load", load)
    monkeypatch.setattr(screenshot, "export_pdf", lambda: calls.append(True))
    try:
        with pytest.raises(TimeoutError, match="waiting for the page size to settle"):
            screenshot.capture("about:blank", str(tmp_path / "capture.pdf"), True, timeout=2)
    finally:
        timer.stop()
    assert calls == []


def test_capture_render_process_termination(screenshot, tmp_path, monkeypatch):

    def load(_url):
        screenshot.page().renderProcessTerminated.emit(
            type(screenshot.page()).CrashedTerminationStatus, 42
        )

    monkeypatch.setattr(screenshot, "load", load)
    with pytest.raises(RuntimeError, match=r"render process terminated \(exit code 42\)"):
        screenshot.capture("about:blank", str(tmp_path / "capture.pdf"), True, timeout=3)


def test_capture_export_exception(screenshot, tmp_path, monkeypatch):

    def load(_url):
        screenshot.page().loadFinished.emit(True)

    def print_pdf():
        msg = "Failed to write the file"
        raise OSError(msg)

    monkeypatch.setattr(screenshot, "load", load)
    monkeypatch.setattr(screenshot, "export_pdf", print_pdf)
    with pytest.raises(OSError, match="Failed to write the file"):
        screenshot.capture("about:blank", str(tmp_path / "capture.pdf"), True, timeout=3)


def test_capture_ignores_late_pdf_callback(screenshot, tmp_path, monkeypatch):
    """A delayed PDF callback cannot complete a later capture."""
    callbacks = []
    monkeypatch.setattr(screenshot, "load", lambda _url: screenshot.page().loadFinished.emit(True))

    def print_pdf(callback, pageLayout):
        callbacks.append(callback)
        if len(callbacks) == 2:
            callbacks[0](b"%PDF-stale")
            callback(b"%PDF-current")

    monkeypatch.setattr(screenshot.page(), "printToPdf", print_pdf)
    first = tmp_path / "first.pdf"
    with pytest.raises(TimeoutError, match="rendering the output"):
        screenshot.capture("about:blank", str(first), True, timeout=2)
    callbacks[0](b"%PDF-late")
    assert screenshot.data == b""
    second = tmp_path / "second.pdf"
    screenshot.capture("about:blank", str(second), True, timeout=5)
    assert screenshot.data == b"%PDF-current"
    assert not first.exists()
    assert not second.exists()


@pytest.mark.parametrize("empty", [False, True])
def test_capture_png_save_failure(screenshot, tmp_path, monkeypatch, empty):
    monkeypatch.setattr(screenshot, "load", lambda _url: screenshot.page().loadFinished.emit(True))

    class Pixmap:
        def save(self, path, _format):
            if empty:
                Path(path).touch()
            return empty

    monkeypatch.setattr(screenshot, "grab", Pixmap)
    message = "produced no output" if empty else "could not save"
    with pytest.raises(RuntimeError, match=message):
        screenshot.capture("about:blank", str(tmp_path / "capture.png"), True, timeout=3)


def test_capture_ignores_old_navigation(screenshot, tmp_path, monkeypatch):
    """A failure queued by a timed-out navigation cannot fail a new capture."""
    old_page = qt_screenshot.QWebEnginePage()
    screenshot.setPage(old_page)
    monkeypatch.setattr(screenshot, "load", lambda _url: None)
    with pytest.raises(TimeoutError, match="loading the page"):
        screenshot.capture("about:blank", str(tmp_path / "first.pdf"), True, timeout=1)

    def load(_url):
        page = screenshot.page()
        assert page is not old_page
        monkeypatch.setattr(page, "contentsSize", lambda: qt_screenshot.QtCore.QSizeF(640, 480))
        monkeypatch.setattr(
            page, "printToPdf", lambda callback, pageLayout: callback(b"%PDF-retry")
        )
        old_page.loadFinished.emit(False)
        old_page.contentsSizeChanged.emit(qt_screenshot.QtCore.QSizeF(1, 1))
        page.loadFinished.emit(True)

    monkeypatch.setattr(screenshot, "load", load)
    screenshot.capture("about:blank", str(tmp_path / "second.pdf"), True, timeout=5)
    assert screenshot.data == b"%PDF-retry"


@pytest.mark.parametrize("timeout", [0, -1, 2_147_484])
def test_reject_invalid_timeout(timeout):
    with pytest.raises(TraitError):
        QtPDFExporter(timeout=timeout)


@pytest.mark.parametrize("mode", ["timeout", "empty", "success"])
def test_exporter_timeout_and_temporary_files(tmp_path, monkeypatch, mode):
    """Pass the configured timeout through and remove output on every exit path."""
    paths = []
    temp_dir = tmp_path / "with spaces # café"
    temp_dir.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_dir))

    class Screenshot:
        def capture(self, url, output_file, paginate, timeout):
            html = Path(url2pathname(urlsplit(url).path))
            output = Path(output_file)
            paths.extend([html, output])
            assert html.parent == temp_dir
            assert "%23" in url
            assert html.read_text(encoding="utf-8") == "<p>notebook</p>"
            assert timeout == 7
            assert paginate
            if mode == "timeout":
                output.write_bytes(b"partial")
                msg = "Qt export timed out"
                raise TimeoutError(msg)
            if mode == "success":
                output.write_bytes(b"%PDF-test")

    exporter = QtPDFExporter(timeout=7)
    monkeypatch.setattr(exporter, "_check_launch_reqs", lambda: Screenshot)
    if mode == "timeout":
        with pytest.raises(TimeoutError, match="timed out"):
            exporter._run_pyqtwebengine("<p>notebook</p>")
    elif mode == "empty":
        with pytest.raises(RuntimeError, match="produced no output"):
            exporter._run_pyqtwebengine("<p>notebook</p>")
    else:
        assert exporter._run_pyqtwebengine("<p>notebook</p>") == b"%PDF-test"

    assert len(paths) == 2
    assert all(not path.exists() for path in paths)
