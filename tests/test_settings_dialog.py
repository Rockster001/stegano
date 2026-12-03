from types import MethodType, SimpleNamespace
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from audio_manager import AudioManager
from Stegano import SteganographyApp
from settings_dialog import (
    AUDIO_SETTING_KEYS,
    DEFAULT_AUDIO_SETTINGS,
    SettingsDialog,
)


def _app():
    return QApplication.instance() or QApplication([])


def _settings(tmp_path):
    settings = QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.IniFormat,
    )
    settings.clear()
    return settings


def test_reset_options_only_change_the_dialog_draft(tmp_path):
    app = _app()
    settings = _settings(tmp_path)
    saved = {
        "music_enabled": False,
        "music_volume": 35,
        "sfx_enabled": False,
    }
    for name, key in AUDIO_SETTING_KEYS.items():
        settings.setValue(key, saved[name])
    settings.sync()
    previews = []
    dialog = SettingsDialog(
        settings,
        saved,
        preview_callback=previews.append,
    )

    dialog.reset_button.menu().actions()[0].trigger()
    assert dialog.values() == DEFAULT_AUDIO_SETTINGS
    assert previews[-1] == DEFAULT_AUDIO_SETTINGS
    assert settings.value(AUDIO_SETTING_KEYS["music_enabled"], type=bool) is False
    assert settings.value(AUDIO_SETTING_KEYS["music_volume"], type=int) == 35
    assert settings.value(AUDIO_SETTING_KEYS["sfx_enabled"], type=bool) is False

    dialog.reset_button.menu().actions()[1].trigger()
    assert dialog.values() == saved
    assert previews[-1] == saved
    dialog.cancel_button.click()
    assert dialog.result() == QDialog.Rejected
    dialog.deleteLater()
    app.processEvents()


def test_audio_changes_preview_immediately_without_persisting(tmp_path):
    app = _app()
    settings = _settings(tmp_path)
    saved = {
        "music_enabled": True,
        "music_volume": 60,
        "sfx_enabled": True,
    }
    previews = []
    dialog = SettingsDialog(
        settings,
        saved,
        preview_callback=previews.append,
    )

    dialog.music_volume.setValue(42)
    assert previews[-1] == {
        "music_enabled": True,
        "music_volume": 42,
        "sfx_enabled": True,
    }
    dialog.music_enabled.setChecked(False)
    assert previews[-1]["music_enabled"] is False
    dialog.sfx_enabled.setChecked(False)
    assert previews[-1]["sfx_enabled"] is False
    assert not settings.contains(AUDIO_SETTING_KEYS["music_volume"])

    dialog.cancel_button.click()
    dialog.deleteLater()
    app.processEvents()


def test_settings_help_button_explains_controls_and_preview(
    tmp_path,
    monkeypatch,
):
    app = _app()
    settings = _settings(tmp_path)
    shown = []
    monkeypatch.setattr(
        "settings_dialog.QMessageBox.information",
        lambda _parent, title, text: shown.append((title, text)),
    )
    dialog = SettingsDialog(settings, DEFAULT_AUDIO_SETTINGS)
    dialog.show()
    app.processEvents()
    initial_size_hint = dialog.sizeHint()

    dialog.help_button.click()

    assert shown[0][0] == "Settings Help"
    assert "preview immediately" in shown[0][1]
    assert "Cancel restores" in shown[0][1]
    assert dialog.sizeHint() == initial_size_hint
    dialog.close()
    app.processEvents()


def test_save_settings_persists_the_draft(tmp_path):
    app = _app()
    settings = _settings(tmp_path)
    initial = dict(DEFAULT_AUDIO_SETTINGS)
    dialog = SettingsDialog(settings, initial)
    dialog.music_enabled.setChecked(False)
    dialog.music_volume.setValue(42)
    dialog.sfx_enabled.setChecked(False)

    dialog.save_button.click()

    assert dialog.result() == QDialog.Accepted
    assert settings.value(AUDIO_SETTING_KEYS["music_enabled"], type=bool) is False
    assert settings.value(AUDIO_SETTING_KEYS["music_volume"], type=int) == 42
    assert settings.value(AUDIO_SETTING_KEYS["sfx_enabled"], type=bool) is False
    dialog.deleteLater()
    app.processEvents()


def test_audio_defaults_load_from_settings_and_apply_to_controls(tmp_path):
    app = _app()
    settings = _settings(tmp_path)
    values = {
        "music_enabled": False,
        "music_volume": 35,
        "sfx_enabled": False,
    }
    for name, key in AUDIO_SETTING_KEYS.items():
        settings.setValue(key, values[name])

    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.settings = settings
    assert window._read_audio_defaults() == values

    audio_calls = []
    window.audio = SimpleNamespace(
        set_music_volume=lambda value: audio_calls.append(
            ("volume", value)
        ),
        set_music_enabled=lambda value: audio_calls.append(
            ("music", value)
        ),
        sfx_enabled=True,
    )
    window._previous_music_volume = 60
    window._is_muted = False
    window.mus_vol = QSlider()
    window.mus_vol_label = QLabel()
    window.music_mute_btn = QPushButton()
    window.sfx_btn = QPushButton()

    window._apply_audio_defaults(values)

    assert audio_calls == [("volume", 35), ("music", False)]
    assert window._previous_music_volume == 35
    assert window._is_muted
    assert window.mus_vol.value() == 0
    assert window.music_mute_btn.text() == "🔇 Music"
    assert window.sfx_btn.text() == "🔇 SFX"
    assert window.audio.sfx_enabled is False
    window.deleteLater()
    app.processEvents()


def test_clicking_outside_settings_restores_audio_values(tmp_path):
    app = _app()
    saved = {
        "music_enabled": False,
        "music_volume": 35,
        "sfx_enabled": False,
    }
    settings = _settings(tmp_path)
    for name, key in AUDIO_SETTING_KEYS.items():
        settings.setValue(key, saved[name])

    window = QMainWindow()
    window.settings = settings
    window._audio_defaults = dict(saved)
    window._settings_dialog = None
    window._previous_music_volume = 35
    window._is_muted = True
    audio_calls = []
    window.audio = SimpleNamespace(
        set_music_volume=lambda value: audio_calls.append(("volume", value)),
        set_music_enabled=lambda value: audio_calls.append(("music", value)),
        sfx_enabled=False,
    )
    window.mus_vol = QSlider()
    window.mus_vol_label = QLabel()
    window.music_mute_btn = QPushButton()
    window.sfx_btn = QPushButton()
    window._apply_audio_defaults = MethodType(
        SteganographyApp._apply_audio_defaults,
        window,
    )
    window._preview_audio_defaults = MethodType(
        SteganographyApp._preview_audio_defaults,
        window,
    )
    window._finish_settings_dialog = MethodType(
        SteganographyApp._finish_settings_dialog,
        window,
    )
    window._open_settings = MethodType(
        SteganographyApp._open_settings,
        window,
    )
    central = QWidget()
    layout = QVBoxLayout(central)
    outside_button = QPushButton("Outside")
    layout.addWidget(outside_button)
    window.setCentralWidget(central)
    clicked = []
    outside_button.clicked.connect(lambda: clicked.append(True))
    window.show()
    app.processEvents()
    window._open_settings()
    dialog = window._settings_dialog
    assert dialog is not None
    dialog.music_enabled.setChecked(True)
    dialog.music_volume.setValue(72)
    dialog.sfx_enabled.setChecked(True)

    QTest.mouseClick(outside_button, Qt.LeftButton)

    assert not dialog.isVisible()
    assert clicked == []
    assert window._settings_dialog is None
    assert audio_calls[-2:] == [("volume", 35), ("music", False)]
    assert window._audio_defaults == saved
    assert window.audio.sfx_enabled is False
    assert window.mus_vol.value() == 0
    assert settings.value(AUDIO_SETTING_KEYS["music_volume"], type=int) == 35
    window.deleteLater()
    app.processEvents()


def test_audio_manager_uses_saved_volume_when_starting_music(
    tmp_path,
    monkeypatch,
):
    app = _app()
    monkeypatch.setattr(
        AudioManager,
        "_ensure_audio_files",
        lambda _self: None,
    )
    monkeypatch.setattr(
        AudioManager,
        "_load_sounds",
        lambda _self: None,
    )
    manager = AudioManager()
    music_directory = tmp_path / "audio" / "music"
    music_directory.mkdir(parents=True)
    (music_directory / "idle.wav").write_bytes(b"")
    manager.base_dir = str(tmp_path)
    volumes = []
    sources = []
    manager.music_player = SimpleNamespace(
        stop=lambda: None,
        setMedia=sources.append,
        play=lambda: None,
    )
    manager.music_player.setVolume = volumes.append

    manager.set_music_volume(37)
    manager.set_music("idle")

    assert manager.music_volume == 37
    assert volumes == [37, 37]
    assert os.path.normcase(
        sources[0].canonicalUrl().toLocalFile()
    ) == os.path.normcase(
        str(music_directory / "idle.wav")
    )
    app.processEvents()
