import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QLineEdit, QMainWindow, QTextBrowser

import Stegano
from Stegano import SteganographyApp


def test_load_and_replace_remember_a_separate_load_folder(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    image_default = tmp_path / "Images"
    first_load = tmp_path / "first-load"
    second_load = tmp_path / "second-load"
    save_folder = tmp_path / "Output"
    for folder in (image_default, first_load, second_load, save_folder):
        folder.mkdir()

    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.worker_running = False
    window.audio = SimpleNamespace(play_sfx=lambda *_args: None)
    window.settings = QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.IniFormat,
    )
    window.settings.setValue("saveLastDir", str(save_folder))
    monkeypatch.setattr(Stegano, "images_dir", lambda: str(image_default))
    selected_paths = [
        str(first_load / "first.png"),
        str(second_load / "replacement.png"),
    ]
    dialog_calls = []

    def fake_open_dialog(*args):
        dialog_calls.append((args[1], args[2]))
        return selected_paths.pop(0), ""

    monkeypatch.setattr(Stegano.QFileDialog, "getOpenFileName", fake_open_dialog)
    loaded_images = []
    window._load_image = lambda path, **kwargs: loaded_images.append((path, kwargs))

    window._select_image()
    assert dialog_calls[0] == ("Select Image", str(image_default))
    assert window.settings.value("loadLastDir") == str(first_load)
    assert window.settings.value("saveLastDir") == str(save_folder)

    window._replace_image()
    assert dialog_calls[1] == ("Replace Image", str(first_load))
    assert window.settings.value("loadLastDir") == str(second_load)
    assert window.settings.value("saveLastDir") == str(save_folder)
    assert loaded_images == [
        (str(first_load / "first.png"), {}),
        (str(second_load / "replacement.png"), {"carry_composition": True}),
    ]

    window.deleteLater()
    app.processEvents()


def test_first_save_uses_output_default_not_load_location(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    load_folder = tmp_path / "previous-load"
    load_folder.mkdir()
    output_default = tmp_path / "Stegano" / "Output"
    monkeypatch.setattr(Stegano, "output_dir", lambda: str(output_default))

    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.worker_running = False
    window._editing_layer = 1
    window._message1_buffer = "test message"
    window._message2_buffer = ""
    window.text_area = QTextBrowser(window)
    window.text_area.setPlainText("test message")
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window._loaded_image_format = "none"
    window._decoded_layer2_blob = None
    window.available_capacity_bits = 100000
    window.magic_header = b"header"
    window.delimiter = "\x00\x00\x03"
    window._cleared_source_path = None
    window.current_image_path = str(tmp_path / "carrier.png")
    window.current_image_has_alpha = False
    window.settings = QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.IniFormat,
    )
    window.settings.setValue("loadLastDir", str(load_folder))
    initial_paths = []
    monkeypatch.setattr(
        Stegano.QFileDialog,
        "getSaveFileName",
        lambda *args: (initial_paths.append(args[2]) or ("", "")),
    )

    window._encode_msg()

    assert output_default.is_dir()
    assert initial_paths == [str(output_default / "carrier_steganosed")]
    assert window.settings.value("loadLastDir") == str(load_folder)
    assert not window.settings.contains("saveLastDir")

    window.deleteLater()
    app.processEvents()


def test_legacy_shared_folder_migrates_without_relinking_new_preferences(tmp_path):
    legacy_folder = tmp_path / "previous"
    new_load_folder = tmp_path / "new-load"
    legacy_folder.mkdir()
    new_load_folder.mkdir()

    window = SteganographyApp.__new__(SteganographyApp)
    window.settings = QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.IniFormat,
    )
    window.settings.setValue("lastDir", str(legacy_folder))

    assert window._last_directory("loadLastDir", "images-default") == str(
        legacy_folder
    )
    assert window._last_directory("saveLastDir", "output-default") == str(
        legacy_folder
    )
    window.settings.setValue("loadLastDir", str(new_load_folder))

    assert window._last_directory("loadLastDir", "images-default") == str(
        new_load_folder
    )
    assert window._last_directory("saveLastDir", "output-default") == str(
        legacy_folder
    )


