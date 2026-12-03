import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QRect
from PyQt5.QtGui import QPaintEvent
from PyQt5.QtWidgets import QApplication, QMainWindow

import Stegano
from Stegano import SteganographyApp


def test_startup_music_waits_until_first_window_paint(monkeypatch):
    app = QApplication.instance() or QApplication([])
    music_requests = []
    scheduled_callbacks = []

    monkeypatch.setattr(Stegano.AudioManager, "_ensure_audio_files", lambda self: None)
    monkeypatch.setattr(Stegano.AudioManager, "_load_sounds", lambda self: None)
    monkeypatch.setattr(
        Stegano.AudioManager,
        "set_music",
        lambda self, mode: music_requests.append(mode),
    )
    audio = Stegano.AudioManager()
    assert music_requests == []

    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.audio = audio
    window._startup_music_started = False
    monkeypatch.setattr(
        Stegano.QTimer,
        "singleShot",
        lambda _delay, callback: scheduled_callbacks.append(callback),
    )

    window.paintEvent(QPaintEvent(QRect(0, 0, 10, 10)))

    assert music_requests == []
    assert len(scheduled_callbacks) == 1
    scheduled_callbacks[0]()
    assert music_requests == ["idle"]

    window.paintEvent(QPaintEvent(QRect(0, 0, 10, 10)))
    assert len(scheduled_callbacks) == 1
    window.deleteLater()
    app.processEvents()
