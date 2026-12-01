import os
import tempfile
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QMainWindow, QPushButton, QTextBrowser

import Stegano
from Stegano import SteganographyApp


def test_clicking_focused_layer_two_password_shows_layer_two():
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window.text_area = QTextBrowser(window)
    window.text_area.setReadOnly(True)
    window.watermark = QLabel("DECODED", window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window._concealed_layers = set()
    window._editing_layer = 2
    window._currently_shown_layer = 1
    window._decoded_layer1_is_encrypted = False
    window._decoded_layer2_is_encrypted = False
    window._decoded_layer1_password = None
    window._layer2_decode_passwords = None
    window._decoded_layer1_message = "first layer"
    window._decoded_layer2_message = "second layer"
    window._message1_buffer = ""
    window._message2_buffer = ""
    window._tooltip_map = {}
    window.help_mode_active = False
    window._update_pass_field_highlight = lambda: None
    window._update_counter = lambda: None
    window._update_watermark = lambda: None
    event = QMouseEvent(
        QEvent.MouseButtonPress,
        QPointF(0, 0),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier,
    )

    window.eventFilter(window.pwd_input2, event)

    assert window._currently_shown_layer == 2
    assert window.text_area.toPlainText() == "second layer"
    window.deleteLater()
    app.processEvents()


def test_password_strength_meter_tracks_active_password_field():
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window.text_area = QTextBrowser(window)
    window.password_strength_updates = []
    window.password_strength_indicator = SimpleNamespace(
        update_strength=window.password_strength_updates.append
    )
    window._editing_layer = 1
    window._currently_shown_layer = 0
    window._message1_buffer = ""
    window._message2_buffer = ""
    window._decoded_layer1_message = ""
    window._decoded_layer2_message = ""
    window._decoded_layer1_is_encrypted = False
    window._decoded_layer2_is_encrypted = False
    window._decoded_layer1_password = None
    window._layer2_decode_passwords = None
    window._concealed_layers = set()
    window._edit_authorized_layers = set()
    window.watermark = QLabel("DECODED", window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window._update_watermark = lambda: None
    window._update_counter = lambda: None
    window.pwd_input.textChanged.connect(window._on_password_changed)
    window.pwd_input2.textChanged.connect(window._on_pass2_changed)

    window.pwd_input.setText("first password")
    assert window.password_strength_updates[-1] == "first password"

    window._switch_to_layer(2)
    window.pwd_input2.setText("second password")
    assert window.password_strength_updates[-1] == "second password"

    window._switch_to_layer(1)
    assert window.password_strength_updates[-1] == "first password"

    window.deleteLater()
    app.processEvents()


@pytest.mark.parametrize(
    (
        "password_field_name",
        "handler_name",
        "layer",
        "changed_password",
        "expected_text",
        "expected_watermark",
        "expected_layer",
    ),
    [
        (
            "pwd_input",
            "_on_password_changed",
            1,
            "",
            "",
            "PASSWORD REQUIRED",
            0,
        ),
        (
            "pwd_input",
            "_on_password_changed",
            1,
            "incorrect password",
            "",
            "PASSWORD REQUIRED",
            0,
        ),
        (
            "pwd_input2",
            "_on_pass2_changed",
            2,
            "",
            "first layer",
            "DECODED",
            1,
        ),
        (
            "pwd_input2",
            "_on_pass2_changed",
            2,
            "incorrect password",
            "first layer",
            "DECODED",
            1,
        ),
    ],
)
def test_password_change_hides_previously_decoded_encrypted_message(
    password_field_name,
    handler_name,
    layer,
    changed_password,
    expected_text,
    expected_watermark,
    expected_layer,
):
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    password_field = getattr(window, password_field_name)
    password_field.setText("correct password")
    window.text_area = QTextBrowser(window)
    window.text_area.setReadOnly(True)
    window.text_area.setPlainText("decrypted secret")
    window.watermark = QLabel("DECODED", window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window.save_btn = QPushButton(window)
    window.cancel_btn = QPushButton(window)
    window._decoded_layer1_is_encrypted = True
    window._decoded_layer2_is_encrypted = layer == 2
    window._decoded_layer1_password = (
        "correct password" if layer == 1 else "first password"
    )
    window._concealed_layers = set()
    window._layer2_decode_passwords = (
        ("first password", "correct password") if layer == 2 else None
    )
    if layer == 2:
        window.pwd_input.setText("first password")
    window.original_message = "decrypted secret"
    window._decoded_layer1_message = "first layer" if layer == 2 else "decrypted secret"
    window._decoded_layer2_message = "decrypted secret" if layer == 2 else ""
    window._decoded_layer2_blob = None
    window._message1_buffer = "first layer" if layer == 2 else "decrypted secret"
    window._message2_buffer = "decrypted secret" if layer == 2 else ""
    window._currently_shown_layer = layer
    window._editing_layer = layer
    window._update_password_strength_for_active_field = lambda: None
    window._update_counter = lambda: None
    window._update_watermark = lambda: None
    window._update_pass_field_highlight = lambda: None
    window.audio = SimpleNamespace(play_sfx=lambda *_: None)
    window.status_messages = []
    window._status = lambda *args: window.status_messages.append(args)
    password_field.textChanged.connect(getattr(window, handler_name))

    password_field.setText(changed_password)
    assert window.text_area.toPlainText() == expected_text
    assert window.text_area.isReadOnly()
    assert window.watermark.text() == expected_watermark
    assert window._currently_shown_layer == expected_layer
    assert window._decoded_layer1_message == (
        "first layer" if layer == 2 else "decrypted secret"
    )
    assert window._decoded_layer2_message == (
        "decrypted secret" if layer == 2 else ""
    )
    assert window._message1_buffer == (
        "first layer" if layer == 2 else "decrypted secret"
    )
    assert window._message2_buffer == (
        "decrypted secret" if layer == 2 else ""
    )
    assert window._concealed_layers == {layer}
    assert window.status_messages
    if layer == 2:
        assert window.original_message == "first layer"
        assert not window.edit_btn.isHidden()
        window._switch_to_layer(2)
        assert window.text_area.toPlainText() == ""
        assert window._decoded_layer2_message == "decrypted secret"
        window._switch_to_layer(1)
        assert window.text_area.toPlainText() == "first layer"
        window._enter_edit_mode()
        window._switch_to_layer(2)
        assert window.text_area.toPlainText() == ""
        assert window._decoded_layer2_message == "decrypted secret"
        window._cancel_edit()
        assert window.text_area.toPlainText() == "first layer"
        assert window._currently_shown_layer == 1
    else:
        assert window.original_message == ""
        assert window.edit_btn.isHidden()
        assert window.copy_btn.isHidden()
    window.deleteLater()
    app.processEvents()


def test_clearing_pass2_before_layer_two_is_revealed_does_not_change_view():
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window.pwd_input.setText("first-pass")
    window.pwd_input2.setText("second-pass")
    window.pwd_input2.setText("unverified password")
    window.text_area = QTextBrowser(window)
    window.text_area.setReadOnly(True)
    window.text_area.setPlainText("first layer")
    window.watermark = QLabel("DECODED", window)
    window._decoded_layer1_is_encrypted = False
    window._decoded_layer2_is_encrypted = False
    window._decoded_layer1_password = None
    window._decoded_layer1_message = "first layer"
    window._decoded_layer2_message = ""
    window._concealed_layers = set()
    window._currently_shown_layer = 1
    window.original_message = "first layer"
    window._update_password_strength_for_active_field = lambda: None
    window._update_counter = lambda: None
    window._update_watermark = lambda: None
    window._update_pass_field_highlight = lambda: None
    window.status_messages = []
    window._status = lambda *args: window.status_messages.append(args)
    window.pwd_input2.textChanged.connect(window._on_pass2_changed)

    window.pwd_input2.clear()

    assert window.text_area.toPlainText() == "first layer"
    assert window.watermark.text() == "DECODED"
    assert window._concealed_layers == set()
    assert window.status_messages == []
    window.deleteLater()
    app.processEvents()


def test_clearing_pass1_conceals_both_retained_layers():
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input.setText("first password")
    window.pwd_input2 = QLineEdit(window)
    window.text_area = QTextBrowser(window)
    window.text_area.setReadOnly(True)
    window.text_area.setPlainText("second layer")
    window.watermark = QLabel("DECODED", window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window.save_btn = QPushButton(window)
    window.cancel_btn = QPushButton(window)
    window._decoded_layer1_is_encrypted = True
    window._decoded_layer2_is_encrypted = False
    window._decoded_layer1_password = "first password"
    window._decoded_layer1_message = "first layer"
    window._decoded_layer2_message = "second layer"
    window._concealed_layers = set()
    window._currently_shown_layer = 2
    window.original_message = "second layer"
    window._update_password_strength_for_active_field = lambda: None
    window._update_counter = lambda: None
    window._update_watermark = lambda: None
    window._update_pass_field_highlight = lambda: None
    window._status = lambda *_args: None
    window.pwd_input.textChanged.connect(window._on_password_changed)

    window.pwd_input.clear()

    assert window.text_area.toPlainText() == ""
    assert window.watermark.text() == "PASSWORD REQUIRED"
    assert window._concealed_layers == {1, 2}
    assert window._decoded_layer1_message == "first layer"
    assert window._decoded_layer2_message == "second layer"
    window.deleteLater()
    app.processEvents()


def test_clearing_password_does_not_hide_unencrypted_message():
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input.setText("ignored password")
    window.pwd_input2 = QLineEdit(window)
    window.text_area = QTextBrowser(window)
    window.text_area.setReadOnly(True)
    window.text_area.setPlainText("unencrypted message")
    window._decoded_layer1_is_encrypted = False
    window._decoded_layer2_is_encrypted = False
    window._decoded_layer1_password = None
    window._layer2_decode_passwords = None
    window._concealed_layers = set()
    window._update_password_strength_for_active_field = lambda: None
    window._update_counter = lambda: None
    window.pwd_input.textChanged.connect(window._on_password_changed)

    window.pwd_input.clear()

    assert window.text_area.toPlainText() == "unencrypted message"
    window.deleteLater()
    app.processEvents()


def test_successful_layer_two_decode_displays_layer_two(monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window.pwd_input.setText("first-pass")
    window.pwd_input2.setText("second-pass")
    window.text_area = QTextBrowser(window)
    window.watermark = QLabel(window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window.save_btn = QPushButton(window)
    window.cancel_btn = QPushButton(window)
    window.audio = SimpleNamespace(play_sfx=lambda *_: None)
    window.current_image_path = "unused.png"
    window.delimiter = "\x00\x00\x03"
    window._editing_layer = 2
    window._currently_shown_layer = 1
    window.original_message = ""
    window._decoded_layer1_message = ""
    window._decoded_layer2_message = ""
    window._decoded_layer1_is_encrypted = False
    window._decoded_layer1_password = None
    window._decoded_layer2_is_encrypted = False
    window._concealed_layers = set()
    window._layer2_decode_passwords = None
    window._edit_authorized_layers = set()
    window._loaded_image_is_encrypted = True
    window._message1_buffer = ""
    window._message2_buffer = ""
    window._tooltip_map = {}
    window.help_mode_active = False
    window._set_worker = lambda _: None
    window._update_watermark = lambda: None
    window._save_password_to_list = lambda _: None
    window._status = lambda *_: None
    window._update_counter = lambda: None
    window._update_pass_field_highlight = lambda: None
    window._update_password_strength_for_active_field = lambda: None
    window.pwd_input.textChanged.connect(window._on_password_changed)
    window.pwd_input2.textChanged.connect(window._on_pass2_changed)
    monkeypatch.setattr(Stegano, "extract_dual_layer2_blob", lambda *_: b"layer2")

    window._on_decode_result(
        "second layer", True, 2, "first-pass", "second-pass", "first layer", "dual"
    )

    assert window._currently_shown_layer == 2
    assert window.text_area.toPlainText() == "second layer"
    assert window._decoded_layer1_is_encrypted

    window.eventFilter(window.pwd_input, QEvent(QEvent.FocusIn))

    assert window._currently_shown_layer == 1
    assert window.text_area.toPlainText() == "first layer"
    assert window.original_message == "first layer"

    window._enter_edit_mode()
    window._switch_to_layer(2)
    assert window.text_area.toPlainText() == "second layer"
    window.pwd_input2.clear()
    assert window.text_area.toPlainText() == "second layer"
    window._cancel_edit()

    assert window.text_area.toPlainText() == "first layer"
    window._enter_edit_mode()
    window.pwd_input.clear()
    assert window.text_area.toPlainText() == "first layer"
    window._cancel_edit()

    assert window.text_area.toPlainText() == ""
    assert window.watermark.text() == "PASSWORD REQUIRED"
    assert window._decoded_layer1_message == "first layer"
    assert window._decoded_layer2_message == "second layer"
    window.deleteLater()
    app.processEvents()


def test_clear_for_reuse_resets_message_state_and_protects_source(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    source_path = tmp_path / "used.png"
    source_path.write_bytes(b"original image")
    tempdir = tempfile.TemporaryDirectory(prefix="stegano-ui-test-")
    clean_path = os.path.join(tempdir.name, "clean_cover.png")
    with open(clean_path, "wb") as clean_image:
        clean_image.write(b"clean working image")

    window._clean_cover_tempdir = None
    window._clean_cover_path = None
    window._cleared_source_path = None
    window._pending_clean_cover_tempdir = tempdir
    window._pending_clean_cover_path = clean_path
    window.current_image_path = str(source_path)
    window.pwd_input = QLineEdit(window)
    window.pwd_input.setText("old-password")
    window.pwd_input2 = QLineEdit(window)
    window.pwd_input2.setText("old-password-two")
    window.text_area = QTextBrowser(window)
    window.text_area.setPlainText("old hidden message")
    window.text_area.setReadOnly(True)
    window.watermark = QLabel(window)
    window.edit_btn = QPushButton(window)
    window.copy_btn = QPushButton(window)
    window.save_btn = QPushButton(window)
    window.cancel_btn = QPushButton(window)
    window.original_message = "old hidden message"
    window._layer2_active = True
    window._editing_layer = 2
    window._message1_buffer = "old layer one"
    window._message2_buffer = "old layer two"
    window._decoded_layer1_message = "old layer one"
    window._decoded_layer2_message = "old layer two"
    window._decoded_layer2_blob = b"old layer two blob"
    window._decoded_layer1_is_encrypted = True
    window._decoded_layer2_is_encrypted = True
    window._decoded_layer1_password = "old-password"
    window._concealed_layers = set()
    window._layer2_decode_passwords = ("old-password", "old-password-two")
    window._edit_authorized_layers = {1, 2}
    window._currently_shown_layer = 2
    window._loaded_image_format = "dual"
    window._loaded_image_has_message = True
    window._loaded_image_is_encrypted = True
    window.password_strength_indicator = SimpleNamespace(update_strength=lambda _: None)
    window._set_worker = lambda _: None
    window._update_watermark = lambda: None
    window._update_counter = lambda: None
    window._status = lambda *_: None
    window.audio = SimpleNamespace(play_sfx=lambda *_: None)
    window.worker_running = False
    window.delimiter = "\x00\x00\x03"

    window._on_clear_for_reuse_success("OK")

    assert window.current_image_path == clean_path
    assert window._clean_cover_path == clean_path
    assert window._cleared_source_path == str(source_path)
    assert source_path.read_bytes() == b"original image"
    assert Stegano._paths_are_same_file(str(source_path), str(source_path))
    assert not Stegano._paths_are_same_file(str(source_path), clean_path)
    assert window.pwd_input.text() == ""
    assert window.pwd_input2.text() == ""
    assert window.text_area.toPlainText() == ""
    assert not window.text_area.isReadOnly()
    assert window._message1_buffer == ""
    assert window._message2_buffer == ""
    assert window._decoded_layer2_blob is None
    assert window._decoded_layer1_password is None
    assert window._edit_authorized_layers == set()
    assert window._editing_layer == 1
    assert window._currently_shown_layer == 0
    assert window._loaded_image_format == "none"
    assert not window._loaded_image_has_message
    assert not window._loaded_image_is_encrypted

    decode_args = {}

    class Signal:
        def connect(self, _callback):
            pass

    class FakeDecodeWorker:
        def __init__(self, path, delimiter, pass1, pass2):
            decode_args["path"] = path
            self.decoding_finished = Signal()
            self.error = Signal()

        def start(self):
            pass

    monkeypatch.setattr(Stegano, "DecodeWorker", FakeDecodeWorker)
    window.pwd_input.setText("old-password")
    window.pwd_input2.setText("old-password-two")
    window._attempt_decode()

    assert decode_args["path"] == clean_path

    window._cleanup_clean_cover_tempdirs()
    window.deleteLater()


def test_clear_for_reuse_save_dialog_requires_manual_filename(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = SteganographyApp.__new__(SteganographyApp)
    QMainWindow.__init__(window)
    window.worker_running = False
    window._editing_layer = 1
    window._message1_buffer = ""
    window._message2_buffer = ""
    window.text_area = QTextBrowser(window)
    window.text_area.setPlainText("replacement message")
    window.pwd_input = QLineEdit(window)
    window.pwd_input2 = QLineEdit(window)
    window._loaded_image_format = "none"
    window._decoded_layer2_blob = None
    window.available_capacity_bits = 100000
    window.magic_header = b"header"
    window.delimiter = "\x00\x00\x03"
    window._cleared_source_path = str(tmp_path / "used.png")
    window.current_image_path = str(tmp_path / "clean_cover.png")
    dialog_arguments = {}

    def fake_get_save_file_name(*args):
        dialog_arguments["initial_path"] = args[2]
        return "", ""

    monkeypatch.setattr(Stegano.QFileDialog, "getSaveFileName", fake_get_save_file_name)

    window._encode_msg()

    assert dialog_arguments["initial_path"] == str(tmp_path)
    app.processEvents()
