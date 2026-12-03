import sys
import os
import logging
import re
import html
import wave
import hashlib
import itertools
import traceback
import platform
import tempfile
from datetime import datetime
import numpy as np
import secrets
from stegano_config import (
    AES_IV_SIZE,
    AES_KEY_SIZE,
    AES_SALT_SIZE,
    DEFAULT_FONT_SIZE,
    DELIMITER,
    DUAL_HEADER,
    LEGACY_HEADER,
    MAX_FILE_SIZE_MB,
    MAX_SAVED_PASSWORDS,
    PBKDF2_ITERATIONS,
    STEALTH_HEADER,
    THUMBNAIL_SIZE,
    TOOLTIP_DELAY_MS,
    TOOLTIP_HEIGHT,
    TOOLTIP_WIDTH,
    VERSION,
    WATERMARK_MAX_SCALE,
    WATERMARK_MAX_SIZE,
    WATERMARK_MIN_SCALE,
    WATERMARK_MIN_SIZE,
    WATERMARK_REF_SIZE,
    ZOOM_MAX,
    ZOOM_MIN,
    ZOOM_STEP,
    TOAST_DURATION_MS,
)
from stegano_core import AES_GCM_MAGIC, _encrypt_bytes_aes, _decrypt_bytes_aes, _encrypt_bytes, encode_image, encode_dual_image, decode_image, decode_dual_image, _embed_bits_and_save, _extract_raw_lsb_bytes, detect_message_format, _extract_dual_layers, _try_decrypt_payload, extract_dual_layer2_blob, encode_dual_image_from_blobs, estimate_encrypted_payload_len, clear_lsb_image
from PIL import Image, ExifTags
from PyQt5.QtGui import QColor, QPalette, QFontMetrics, QKeySequence
from PyQt5.QtGui import QFont, QPixmap, QCursor, QDesktopServices, QIcon
os.environ["QT_LOGGING_RULES"] = ".warning=false;qt.qpa.=false;libpng.*=false"
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QGridLayout, QWidget, QLabel, QPushButton,
    QTextBrowser, QFileDialog, QFrame, QMessageBox, QTextEdit, QLineEdit,
    QScrollArea, QSlider, QSizePolicy, QToolBar, QProgressBar, QMenu, QAction, QListWidget, QShortcut, QDialog
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QTimer, QSettings, QUrl, QEvent, QPoint, QMargins
from PyQt5.QtMultimedia import QSoundEffect, QMediaPlayer, QMediaContent
from app_paths import (
    resource_path,
    images_dir,
    output_dir,
    local_app_data_dir,
    ensure_starter_images,
    write_crash_log,
)
from audio_manager import AudioManager
from settings_dialog import (
    AUDIO_SETTING_KEYS,
    DEFAULT_AUDIO_SETTINGS,
    SettingsDialog,
)
from scratchpad import ScratchpadStorageError, ScratchpadStore, ScratchpadWindow
from password_utils import (
    estimate_password_strength,
    PasswordStrengthMeter,
    SavedPasswordsDialog
)
from ui_components import (
    ToastNotification,
    LoadingSpinner,
    _SuppressStderr,
    CustomHelpTooltip,
    ZoomImageViewer,
    convert_links_to_html
)
from workers import EncodeWorker, DecodeWorker, ImageLoadWorker
from saved_password_store import SavedPasswordStorageError, SavedPasswordStore

from stegano_config import Config

VERSION = Config.VERSION
STEALTH_HEADER = Config.STEALTH_HEADER
LEGACY_HEADER = Config.LEGACY_HEADER
DUAL_HEADER = Config.DUAL_HEADER
DELIMITER = Config.DELIMITER
THUMBNAIL_SIZE = Config.THUMBNAIL_SIZE
MIN_FONT_SIZE = Config.MIN_FONT_SIZE
MAX_FONT_SIZE = Config.MAX_FONT_SIZE
FONT_STEP = Config.FONT_STEP
DEFAULT_FONT_SIZE = Config.DEFAULT_FONT_SIZE
TOOLTIP_WIDTH = Config.TOOLTIP_WIDTH
TOOLTIP_HEIGHT = Config.TOOLTIP_HEIGHT
TOOLTIP_DELAY_MS = Config.TOOLTIP_DELAY_MS
MAX_SAVED_PASSWORDS = Config.MAX_SAVED_PASSWORDS
MAX_FILE_SIZE_MB = Config.MAX_FILE_SIZE_MB
WATERMARK_MIN_SIZE = Config.WATERMARK_MIN_SIZE
WATERMARK_MAX_SIZE = Config.WATERMARK_MAX_SIZE
WATERMARK_REF_SIZE = Config.WATERMARK_REF_SIZE
WATERMARK_MIN_SCALE = Config.WATERMARK_MIN_SCALE
WATERMARK_MAX_SCALE = Config.WATERMARK_MAX_SCALE
ZOOM_STEP = Config.ZOOM_STEP
ZOOM_MIN = Config.ZOOM_MIN
ZOOM_MAX = Config.ZOOM_MAX
AES_KEY_SIZE = Config.AES_KEY_SIZE
AES_SALT_SIZE = Config.AES_SALT_SIZE
AES_IV_SIZE = Config.AES_IV_SIZE
PBKDF2_ITERATIONS = Config.PBKDF2_ITERATIONS
TOAST_DURATION_MS = Config.TOAST_DURATION_MS

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")
logger = logging.getLogger("Stegano")


APP_STYLESHEET = """
QWidget { background-color: transparent; color: #E0E0E0; font-family: "Segoe UI", sans-serif; }
QMainWindow { background-color: transparent; }
QLabel { color: #E0E0E0; font-size: 14px; }
QLabel#TitleText { color: #FFFFFF; font-size: 18px; font-weight: bold; } 
QLabel#Watermark { color: rgba(255, 255, 255, 0.18); font-weight: bold; }
QLabel#StatusText { color: #FFFFFF; font-size: 13px; }
QLabel#CounterText { color: #CCCCCC; font-size: 12px; text-align: right; }
QPushButton { background-color: #366B93; color: white; border: none; padding: 8px 16px; border-radius: 4px; font-size: 13px; font-weight: bold; min-width: 100px; }
QPushButton:hover { background-color: #4A85B8; }
QPushButton:pressed { background-color: #2C547A; }
QPushButton:disabled { background-color: #444444; color: #777777; }
QPushButton#CloseBtn { background-color: transparent; color: #CCCCCC; border: none; font-size: 16px; min-width: 30px; padding: 0; margin: 0; }
QPushButton#CloseBtn:hover { background-color: #E81123; color: white; border-radius: 4px; }
QPushButton#HelpBtn { background-color: transparent; color: #CCCCCC; border: 1px solid #555; font-size: 14px; font-weight: bold; min-width: 28px; max-width: 28px; padding: 2px; border-radius: 14px; }
QPushButton#HelpBtn:hover { background-color: #4A85B8; color: white; border-color: #4A85B8; }
QPushButton#HelpBtnActive { background-color: #4CAF50; color: white; border: 1px solid #66BB6A; font-size: 14px; font-weight: bold; min-width: 28px; max-width: 28px; padding: 2px; border-radius: 14px; }
QPushButton#HelpBtnActive:hover { background-color: #66BB6A; }
QPushButton#MetaToggleBtn { background-color: #4A85B8; color: white; border: 1px solid #555; font-size: 14px; font-weight: bold; border-radius: 4px; padding: 4px 8px; min-width: 32px; min-height: 28px; }
QPushButton#MetaToggleBtn:hover { background-color: #5A9AC8; }
QPushButton#MetaToggleBtn:pressed { background-color: #3A6B98; }
QTextEdit, QTextBrowser { background-color: rgba(30, 30, 30, 0.85); color: #E0E0E0; border: 1px solid rgba(100, 100, 100, 0.5); border-radius: 6px; padding: 12px; selection-background-color: #366B93; }
QLineEdit { background-color: rgba(30, 30, 30, 0.85); color: #E0E0E0; border: 1px solid rgba(100, 100, 100, 0.5); border-radius: 4px; padding: 6px 8px; font-size: 13px; }
QLineEdit:focus { border: 1px solid #4A85B8; }
QFrame#Card { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(25, 25, 25, 0.85), stop:1 rgba(40, 40, 40, 0.85)); border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.1); }
QFrame#TitleBar { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(35, 35, 35, 0.9), stop:1 rgba(50, 50, 50, 0.9)); border-bottom: 1px solid rgba(85, 85, 85, 0.8); }
QScrollBar:vertical, QScrollBar:horizontal { background: rgba(50, 50, 50, 0.8); border: none; border-radius: 4px; margin: 2px; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal { background: rgba(100, 100, 100, 0.7); min-height: 20px; border-radius: 4px; }
QScrollBar::handle:hover { background: rgba(130, 130, 130, 0.9); }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QSlider::groove:horizontal { background: rgba(100,100,100, 0.7); height: 4px; border-radius: 2px; }
QSlider::handle:horizontal { background: #366B93; width: 12px; margin: -5px 0; border-radius: 6px; }
QSlider::handle:horizontal:hover { background: #4CAF50; }
QProgressBar { border: 1px solid rgba(100, 100, 100, 0.5); border-radius: 4px; background-color: rgba(30, 30, 30, 0.85); text-align: center; }
QProgressBar::chunk { background-color: #4CAF50; border-radius: 3px; }
QListWidget { background-color: rgba(30, 30, 30, 0.85); border: 1px solid rgba(100, 100, 100, 0.5); border-radius: 4px; }
QListWidget::item { padding: 8px; color: #E0E0E0; }
QListWidget::item:hover { background-color: rgba(74, 133, 184, 0.3); }
QListWidget::item:selected { background-color: rgba(74, 133, 184, 0.6); }
QDialog { background-color: #1e1e1e; color: #E0E0E0; }
"""

def check_image_for_message(img_path, delim):
    try:
        img = Image.open(img_path).convert("RGB")
        arr = np.array(img)
        flat = arr.reshape(-1) & 1
        usable_len = (flat.size // 8) * 8
        if usable_len == 0: return False, False
        raw_bytes = np.packbits(flat[:usable_len]).tobytes()
        delim_bytes = delim.encode("utf-8")
        idx_stealth = raw_bytes.find(STEALTH_HEADER)
        idx_legacy = raw_bytes.find(LEGACY_HEADER)
        if idx_stealth != -1:
            idx = idx_stealth; header_len = len(STEALTH_HEADER)
        elif idx_legacy != -1:
            idx = idx_legacy; header_len = len(LEGACY_HEADER)
        else:
            return False, False
        payload_start = idx + header_len
        d_idx = raw_bytes[payload_start:].find(delim_bytes)
        if d_idx == -1: return False, False
        payload_bytes = raw_bytes[payload_start : payload_start + d_idx]
        if payload_bytes.startswith(AES_GCM_MAGIC):
            return True, True
        try:
            payload_bytes.decode("utf-8")
            return True, False
        except UnicodeDecodeError:
            return True, True
    except Exception:
        return False, False


def _paths_are_same_file(path_a, path_b):
    if not path_a or not path_b:
        return False
    try:
        return os.path.samefile(path_a, path_b)
    except OSError:
        normalized_a = os.path.normcase(os.path.realpath(os.path.abspath(path_a)))
        normalized_b = os.path.normcase(os.path.realpath(os.path.abspath(path_b)))
        return normalized_a == normalized_b


class SteganographyApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("Steganosaurus", "SteganoApp")
        self._audio_defaults = self._read_audio_defaults()
        self._settings_dialog = None
        self._scratchpad_window = None
        self._scratchpad_text = ""
        self._scratchpad_storage_warning = None
        try:
            self.scratchpad_store = ScratchpadStore(
                local_app_data_dir(),
                resource_path("STEGANO.png"),
            )
        except ScratchpadStorageError as exc:
            self.scratchpad_store = None
            self._scratchpad_storage_warning = str(exc)
        else:
            try:
                self._scratchpad_text = self.scratchpad_store.load()
            except ScratchpadStorageError as exc:
                self._scratchpad_storage_warning = str(exc)
        self._password_storage_warning = None
        self._last_shown_password_storage_warning = None
        self._password_storage_blocked = False
        self._ui_ready = False
        self._saved_password_dialog = None
        self._password_store = SavedPasswordStore(
            self.settings,
            self._get_local_key().hex(),
            _decrypt_bytes_aes,
        )
        self.magic_header = STEALTH_HEADER
        self.delimiter = DELIMITER
        self.current_image_path = ""
        self.current_image_has_alpha = False
        self.available_capacity_bits = 0
        self.worker_running = False
        self.original_message = ""
        self.meta_font_size = DEFAULT_FONT_SIZE
        self.text_font_size = DEFAULT_FONT_SIZE
        self.dragging = False
        self.offset = None
        self.encoderWorker = self.decoderWorker = self.loaderWorker = None
        self._pending_load_path = ""
        self._clean_cover_tempdir = None
        self._clean_cover_path = None
        self._cleared_source_path = None
        self._pending_clean_cover_tempdir = None
        self._pending_clean_cover_path = None
        self._last_focused_pwd_field = None
        self.state = {
            'layer2_active': False,
            'editing_layer': 1,
            'message1_buffer': "",
            'message2_buffer': "",
            'decoded_layer1_message': "",
            'currently_shown_layer': 0,
            'loaded_image_is_encrypted': False,
            'loaded_image_has_message': False,
            'help_mode_active': False,
            'last_focused_pwd_field': None,
            'carry_composition': True
        }
        self.audio = AudioManager()
        self.audio.music_enabled = self._audio_defaults["music_enabled"]
        self.audio.sfx_enabled = self._audio_defaults["sfx_enabled"]
        self.audio.set_music_volume(self._audio_defaults["music_volume"])
        self._startup_music_started = False
        self.ui_state = {
            'tooltip_map': {},
            'help_tooltip': QLabel(),
            'watermark': None,
            'active_viewer': None
        }
        self.help_tooltip = QLabel()
        self.help_tooltip.setFixedSize(400, 120)
        self.help_tooltip.setWordWrap(True)
        self.help_tooltip.setAlignment(Qt.AlignCenter)
        self.help_tooltip.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.help_tooltip.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.help_tooltip.setStyleSheet("QLabel { background-color: #1a1a2e; color: #E0E0E0; border: 2px solid #4A85B8; border-radius: 8px; padding: 12px 16px; font-size: 14px; }")
        self.help_tooltip.hide()
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(QApplication.doubleClickInterval())
        self._click_timer.timeout.connect(self._handle_thumb_single_click)
        self.active_viewer = None
        self._saved_passwords = self._load_saved_passwords()
        self._decoded_layer2_message = ""
        self._decoded_layer1_is_encrypted = False
        self._decoded_layer2_is_encrypted = False
        self._decoded_layer1_password = None
        self._concealed_layers = set()
        self._layer2_decode_passwords = None
        self._edit_authorized_layers = set()
        self._loaded_image_is_encrypted = False
        self._tooltip_map = {}
        self.help_mode_active = False
        self._layer2_active = False
        self._editing_layer = 1
        self._message1_buffer = ""
        self._message2_buffer = ""
        self._decoded_layer1_message = ""
        self._currently_shown_layer = 0
        self._loaded_image_has_message = False
        self.toast_notification = ToastNotification(self)
        self.loading_spinner = LoadingSpinner(self)
        self.password_strength_indicator = PasswordStrengthMeter(self)
        self.capacity_progress_bar = QProgressBar()
        self.capacity_progress_bar.setFixedHeight(8)
        self.capacity_progress_bar.setFixedWidth(80)
        self.capacity_progress_bar.setTextVisible(False)
        self.capacity_progress_bar.setStyleSheet("QProgressBar { border: none; background-color: rgba(100, 100, 100, 0.3); border-radius: 4px; } QProgressBar::chunk { background-color: #4CAF50; border-radius: 4px; }")
        self.capacity_percent_label = QLabel("0%", styleSheet="color:#ccc; min-width:32px;")
        self._previous_music_volume = self._audio_defaults["music_volume"]
        self._is_muted = (
            not self._audio_defaults["music_enabled"]
            or self._audio_defaults["music_volume"] == 0
        )
        self._carry_composition = True
        self.setAcceptDrops(True)
        self._init_ui()
        self._ui_ready = True
        if self._password_storage_warning:
            QTimer.singleShot(0, self._show_password_storage_warning)
        if self._scratchpad_storage_warning:
            QTimer.singleShot(100, self._show_scratchpad_storage_warning)
        QTimer.singleShot(500, self._update_watermark)
        self._restore_window_state()

    def _read_audio_defaults(self):
        values = {}
        for name, default in DEFAULT_AUDIO_SETTINGS.items():
            key = AUDIO_SETTING_KEYS[name]
            if name == "music_volume":
                value = self.settings.value(key, default)
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    logger.warning(
                        "Invalid saved music volume; using default %d",
                        default,
                    )
                    value = default
                values[name] = max(0, min(100, value))
            else:
                values[name] = self.settings.value(
                    key,
                    default,
                    type=bool,
                )
        return values

    def _store_audio_default(self, name, value):
        self._audio_defaults[name] = value
        self.settings.setValue(AUDIO_SETTING_KEYS[name], value)

    def _apply_audio_defaults(self, values):
        self._audio_defaults = dict(values)
        self._preview_audio_defaults(values)

    def _preview_audio_defaults(self, values):
        self._previous_music_volume = values["music_volume"]
        self._is_muted = (
            not values["music_enabled"] or values["music_volume"] == 0
        )
        self.mus_vol.blockSignals(True)
        self.mus_vol.setValue(
            0 if self._is_muted else values["music_volume"]
        )
        self.mus_vol.blockSignals(False)
        self.mus_vol_label.setText(f"{self.mus_vol.value()}%")
        self.music_mute_btn.setText(
            "🔇 Music" if self._is_muted else "🎵 Music"
        )
        self.audio.set_music_volume(values["music_volume"])
        self.audio.set_music_enabled(values["music_enabled"])
        self.audio.sfx_enabled = values["sfx_enabled"]
        self.sfx_btn.setText(
            "🔊 SFX" if values["sfx_enabled"] else "🔇 SFX"
        )

    def _open_settings(self):
        if self._settings_dialog and self._settings_dialog.isVisible():
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return

        saved_values = dict(self._audio_defaults)
        dialog = SettingsDialog(
            self.settings,
            saved_values,
            self,
            self._preview_audio_defaults,
        )
        self._settings_dialog = dialog
        dialog.finished.connect(
            lambda result, settings_dialog=dialog, original=saved_values:
                self._finish_settings_dialog(
                    settings_dialog,
                    original,
                    result,
                )
        )
        dialog.show()

    def _finish_settings_dialog(self, dialog, saved_values, result):
        if self._settings_dialog is not dialog:
            return
        self._settings_dialog = None
        if result == QDialog.Accepted:
            self._apply_audio_defaults(dialog.values())
        else:
            self._apply_audio_defaults(saved_values)
        dialog.deleteLater()

    def _has_unsaved_changes(self):
        if not hasattr(self, 'save_btn') or not self.save_btn.isVisible():
            return False
        current_layer1 = self.text_area.toPlainText() if self._editing_layer == 1 else self._message1_buffer
        current_layer2 = self.text_area.toPlainText() if self._editing_layer == 2 else self._message2_buffer
        if not current_layer1.strip() and not current_layer2.strip():
            return False
        return (
            current_layer1 != self._decoded_layer1_message
            or current_layer2 != self._decoded_layer2_message
        )

    def _has_live_composition(self):
        if self._editing_layer not in (1, 2):
            return False
        text_content = self.text_area.toPlainText().strip()
        pwd1_content = self.pwd_input.text()
        pwd2_content = self.pwd_input2.text()
        return bool(text_content or pwd1_content or pwd2_content)

    def closeEvent(self, event):
        if self._has_unsaved_changes():
            reply = QMessageBox.question(
                self, "Unsaved Message",
                "You have a message that hasn't been saved into an image yet. Quit anyway?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
        try:
            self._persist_scratchpad()
        except ScratchpadStorageError as exc:
            QMessageBox.critical(self, "Scratchpad", str(exc))
            event.ignore()
            return
        self._cleanup_workers()
        self._cleanup_clean_cover_tempdirs()
        if hasattr(self, 'active_viewer') and self.active_viewer:
            try:
                self.active_viewer.close()
            except:
                pass
        self.settings.setValue("geometry", self.saveGeometry())
        self._persist_saved_passwords()
        self.settings.sync()
        event.accept()

    def _persist_scratchpad(self):
        text = (
            self._scratchpad_window.editor.toPlainText()
            if self._scratchpad_window is not None
            else self._scratchpad_text
        )
        if self.scratchpad_store is None:
            if text.strip():
                raise ScratchpadStorageError(
                    self._scratchpad_storage_warning
                    or "Scratchpad storage is unavailable."
                )
            return
        if text.strip():
            self.scratchpad_store.save(text)
        else:
            self.scratchpad_store.delete()
        self._scratchpad_text = text

    def _show_scratchpad_storage_warning(self):
        QMessageBox.warning(
            self,
            "Scratchpad",
            self._scratchpad_storage_warning,
        )

    def _open_scratchpad(self):
        if self._scratchpad_window is None:
            self._scratchpad_window = ScratchpadWindow(
                self.scratchpad_store,
                self._scratchpad_text,
                self._scratchpad_storage_warning,
                self,
            )
        self._scratchpad_window.show()
        self._scratchpad_window.raise_()
        self._scratchpad_window.activateWindow()

    def _get_local_key(self):
        seed = (platform.node() + "steganosaurus-local").encode()
        return hashlib.sha256(seed).digest()

    def _load_saved_passwords(self):
        try:
            passwords = self._password_store.load()
        except SavedPasswordStorageError as exc:
            self._password_storage_blocked = True
            self._report_password_storage_issue(str(exc))
            return []
        if self._password_store.last_warning:
            self._report_password_storage_issue(self._password_store.last_warning)
        return passwords

    def _persist_saved_passwords(self):
        if self._password_storage_blocked:
            return False
        try:
            self._password_store.save(self._saved_passwords)
        except SavedPasswordStorageError as exc:
            self._report_password_storage_issue(str(exc))
            return False
        if self._password_store.last_warning:
            self._report_password_storage_issue(self._password_store.last_warning)
            return False
        return True

    def _report_password_storage_issue(self, message):
        self._password_storage_blocked = True
        self._password_storage_warning = message
        logger.error("Saved-password storage: %s", message)
        if self._ui_ready:
            self._show_password_storage_warning()

    def _show_password_storage_warning(self):
        message = self._password_storage_warning
        if not message or message == self._last_shown_password_storage_warning:
            return
        self._last_shown_password_storage_warning = message
        QMessageBox.warning(
            self,
            "Saved passwords",
            message + "\n\nYour messages and images are unaffected.",
        )

    def _restore_window_state(self):
        screen = QApplication.primaryScreen()
        fs_geometry = screen.geometry()
        self.setGeometry(fs_geometry)
        # Both a maximum AND a minimum, locked to the exact screen size -
        # permanently fullscreen means the window truly can't be resized
        # at all in either direction, not just capped from growing.
        self.setMaximumSize(fs_geometry.width(), fs_geometry.height())
        self.setMinimumSize(fs_geometry.width(), fs_geometry.height())
        self.showFullScreen()

    def _toggle_metadata_panel(self):
        if self.meta_content.isVisible():
            self.meta_content.hide()
            self.meta_toggle_btn.setText("▲")
        else:
            self.meta_content.show()
            self.meta_toggle_btn.setText("▼")

    def _update_undo_redo_buttons(self):
        if hasattr(self, 'undo_btn') and hasattr(self, 'redo_btn'):
            self.undo_btn.setEnabled(self.text_area.document().isUndoAvailable())
            self.redo_btn.setEnabled(self.text_area.document().isRedoAvailable())

    def _show_text_context_menu(self, pos):
        menu = QMenu(self)
        copy_action = QAction("Copy", self)
        copy_action.triggered.connect(self._copy_message)
        menu.addAction(copy_action)
        select_all_action = QAction("Select All", self)
        select_all_action.triggered.connect(self.text_area.selectAll)
        menu.addAction(select_all_action)
        if not self.text_area.isReadOnly():
            menu.addSeparator()
            clear_action = QAction("Clear", self)
            clear_action.triggered.connect(self.text_area.clear)
            menu.addAction(clear_action)
        menu.exec_(self.text_area.mapToGlobal(pos))

    def _validate_file_size(self, file_path):
        try:
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            if file_size_mb > MAX_FILE_SIZE_MB: return False, f"File too large ({file_size_mb:.1f}MB). Maximum size is {MAX_FILE_SIZE_MB}MB."
            return True, ""
        except OSError as e:
            return False, f"Cannot access file: {str(e)}"

    def _cleanup_workers(self):
        for w in [self.encoderWorker, self.decoderWorker, self.loaderWorker]:
            if w and w.isRunning(): w.wait()

    def _cleanup_tempdir(self, tempdir):
        if tempdir is None:
            return
        try:
            tempdir.cleanup()
        except OSError as e:
            logging.warning("Could not remove temporary reuse image: %s", e)

    def _cleanup_clean_cover_tempdirs(self):
        self._cleanup_tempdir(self._clean_cover_tempdir)
        self._cleanup_tempdir(self._pending_clean_cover_tempdir)
        self._clean_cover_tempdir = None
        self._clean_cover_path = None
        self._cleared_source_path = None
        self._pending_clean_cover_tempdir = None
        self._pending_clean_cover_path = None

    def _clear_image_for_reuse(self):
        if self.worker_running:
            return
        if not self.current_image_path:
            self._status("No image loaded", "error")
            return
        if not os.path.isfile(self.current_image_path):
            self._status("The loaded image file is no longer available.", "error")
            return
        if not self.text_area.isReadOnly() and self._has_live_composition():
            reply = QMessageBox.question(
                self, "Clear for Reuse",
                "This will clear the current message and password fields. The original image file will remain unchanged. Continue?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        source_path = self._clean_cover_path or self.current_image_path
        try:
            tempdir = tempfile.TemporaryDirectory(prefix="stegano-reuse-")
        except OSError as e:
            self._status(f"Could not prepare image for reuse: {e}", "error")
            return
        output_path = os.path.join(tempdir.name, "clean_cover.png")
        self._pending_clean_cover_tempdir = tempdir
        self._pending_clean_cover_path = output_path
        self.text_area.setEnabled(False)
        self._set_worker(True)
        self.encoderWorker = EncodeWorker(clear_lsb_image, (source_path, output_path))
        self.encoderWorker.encoding_finished.connect(self._on_clear_for_reuse_success)
        self.encoderWorker.error.connect(self._on_clear_for_reuse_error)
        self.encoderWorker.start()

    def _on_clear_for_reuse_success(self, _result):
        source_path = self._cleared_source_path or self.current_image_path
        previous_tempdir = self._clean_cover_tempdir
        self._clean_cover_tempdir = self._pending_clean_cover_tempdir
        self._clean_cover_path = self._pending_clean_cover_path
        self._cleared_source_path = source_path
        self.current_image_path = self._clean_cover_path
        self._pending_clean_cover_tempdir = None
        self._pending_clean_cover_path = None
        self._decoded_layer1_is_encrypted = False
        self._decoded_layer2_is_encrypted = False
        self._decoded_layer1_password = None
        self._concealed_layers.clear()
        self._layer2_decode_passwords = None
        self._edit_authorized_layers.clear()
        if previous_tempdir is not self._clean_cover_tempdir:
            self._cleanup_tempdir(previous_tempdir)

        self.pwd_input.clear()
        self.pwd_input2.clear()
        self._reset_dual_compose_state()
        self._loaded_image_format = "none"
        self._loaded_image_has_message = False
        self._loaded_image_is_encrypted = False
        self.original_message = ""
        self.text_area.clear()
        self.text_area.setReadOnly(False)
        self.watermark.setText("ENCODE")
        self._update_watermark()
        self.edit_btn.hide()
        self.copy_btn.hide()
        self.save_btn.show()
        self.cancel_btn.show()
        self.text_area.setEnabled(True)
        self.text_area.setFocus()
        self._update_counter()
        self._set_worker(False)
        self._status("Image cleared for reuse. The original file is unchanged.", "success")

    def _on_clear_for_reuse_error(self, error):
        self._cleanup_tempdir(self._pending_clean_cover_tempdir)
        self._pending_clean_cover_tempdir = None
        self._pending_clean_cover_path = None
        self.text_area.setEnabled(True)
        self._set_worker(False)
        self._status(f"Could not clear image for reuse: {error}", "error")

    def _save_password_to_list(self, password):
        if not password or password.strip() == "":
            return
        if password in self._saved_passwords:
            self._saved_passwords.remove(password)
        self._saved_passwords.insert(0, password)
        self._saved_passwords = self._saved_passwords[:MAX_SAVED_PASSWORDS]
        self._persist_saved_passwords()

    def _show_saved_passwords_dialog(self):
        self.audio.play_sfx('click')
        if self._saved_password_dialog and self._saved_password_dialog.isVisible():
            self._saved_password_dialog.raise_()
            self._saved_password_dialog.activateWindow()
            return
        dialog = SavedPasswordsDialog(self._saved_passwords, self)
        self._saved_password_dialog = dialog
        dialog.finished.connect(self._on_saved_passwords_dialog_finished)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_saved_passwords_dialog_finished(self, result):
        dialog = self._saved_password_dialog
        if dialog is None:
            return
        self._saved_password_dialog = None
        if result == QDialog.Accepted and dialog.selected_password:
            target = self._last_focused_pwd_field if self._last_focused_pwd_field in (self.pwd_input, self.pwd_input2) else self.pwd_input
            target.setText(dialog.selected_password)
            if self.current_image_path and os.path.exists(self.current_image_path):
                QTimer.singleShot(100, self._attempt_decode)
        self._saved_passwords = dialog.passwords
        self._persist_saved_passwords()
        dialog.deleteLater()

    def resizeEvent(self, event):
        if hasattr(self, 'background') and self.background:
            cw = self.centralWidget()
            if cw:
                self.container.resize(cw.size())
                self.background.resize(cw.size())
        # Throttle watermark updates to avoid performance issues
        if hasattr(self, '_watermark_timer'):
            self._watermark_timer.stop()
        self._watermark_timer = QTimer(self)
        self._watermark_timer.setSingleShot(True)
        self._watermark_timer.timeout.connect(self._update_watermark)
        self._watermark_timer.start(200)
        super().resizeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(200, self._update_watermark)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._startup_music_started:
            self._startup_music_started = True
            QTimer.singleShot(0, lambda: self.audio.set_music("idle"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and hasattr(self, 'title_bar') and event.y() <= self.title_bar.height():
            self.dragging = True
            self.offset = event.globalPos() - self.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and self.offset:
            self.move(event.globalPos() - self.offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.dragging = False

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.webp')):
                    event.acceptProposedAction()
                    if hasattr(self, 'ws_frame'):
                        self.ws_frame.setStyleSheet("QFrame#Card { background-color: rgba(74, 133, 184, 0.3); border: 2px dashed #4A85B8; border-radius: 8px; }")
                    return
        event.ignore()

    def dragLeaveEvent(self, event):
        if hasattr(self, 'ws_frame'): self.ws_frame.setStyleSheet("")
        event.accept()

    def dropEvent(self, event):
        if hasattr(self, 'ws_frame'): self.ws_frame.setStyleSheet("")
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.webp')):
                    self.audio.play_sfx('click')
                    self._load_image(path)
                    self.toast_notification.show_toast(f"Loaded: {os.path.basename(path)}")
                    event.acceptProposedAction()
                    return
        event.ignore()

    def _register_tooltip(self, widget, text):
        self._tooltip_map[widget] = text
        widget.setAttribute(Qt.WA_Hover)
        widget.installEventFilter(self)

    def _retain_size_when_hidden(self, widget):
        sp = widget.sizePolicy()
        sp.setRetainSizeWhenHidden(True)
        widget.setSizePolicy(sp)

    def _toggle_help_mode(self):
        self.help_mode_active = not self.help_mode_active
        self.audio.play_sfx('click')
        if self.help_mode_active:
            self.help_btn.setObjectName("HelpBtnActive")
            self.help_btn.setText("?")
            self.setCursor(Qt.WhatsThisCursor)
            self._enable_panel_tooltips(True)
        else:
            self.help_btn.setObjectName("HelpBtn")
            self.help_btn.setText("?")
            self.setCursor(Qt.ArrowCursor)
            self.help_tooltip.hide()
            self._enable_panel_tooltips(False)
        self.help_btn.style().unpolish(self.help_btn)
        self.help_btn.style().polish(self.help_btn)

    def _enable_panel_tooltips(self, enable):
        panels_to_toggle = [
            (self.meta_display, "Shows file information, dimensions, capacity, and EXIF data for the loaded image."),
            (self.text_area, "Displays decoded messages or enter text to encode. Click text to start editing. Click links to open in browser."),
            (self.thumb, "Preview of the loaded image. Click to view full size. Double-click to load a new image. You can also drag-and-drop an image here."),
            (self.pwd_input, "Enter password for AES-256 encryption. Leave empty for no encryption."),
            (self.capacity_progress_bar, "Shows message capacity usage. Green = safe, Yellow = warning, Red = full."),
        ]
        if hasattr(self, 'pwd_memory_btn'):
            panels_to_toggle.append((self.pwd_memory_btn, "View and manage saved passwords. Passwords are automatically saved when used."))
        for widget, tooltip_text in panels_to_toggle:
            if enable: widget.setToolTip(tooltip_text)
            else: widget.setToolTip("")

    def _position_tooltip(self, obj):
        screen = QApplication.primaryScreen().geometry()
        tooltip_width = self.help_tooltip.width()
        tooltip_height = self.help_tooltip.height()
        widget_pos = obj.mapToGlobal(QPoint(0, 0))
        widget_width = obj.width()
        widget_height = obj.height()
        x = widget_pos.x() + (widget_width // 2) - (tooltip_width // 2)
        y = widget_pos.y() + widget_height + 10
        if x + tooltip_width > screen.right(): x = screen.right() - tooltip_width - 10
        if x < screen.left(): x = screen.left() + 10
        if y + tooltip_height > screen.bottom(): y = widget_pos.y() - tooltip_height - 10
        if y < screen.top(): y = screen.top() + 10
        self.help_tooltip.move(x, y)

    def _setup_bg(self, container):
        self.background = QLabel(container)
        self.background.setScaledContents(True)
        self.background.lower()
        p = (
            self.scratchpad_store.background_path
            if self.scratchpad_store is not None
            else resource_path("STEGANO.png")
        )
        if os.path.exists(p):
            with _SuppressStderr():
                pix = QPixmap(p)
            self.background.setPixmap(pix) if not pix.isNull() else self.background.setStyleSheet("background:#1a1a1a")
        else:
            self.background.setStyleSheet("background:#1a1a1a")
        self.background.resize(container.size())

    def _update_watermark(self):
        if not hasattr(self, 'watermark') or not hasattr(self, 'ws_frame'): return
        text = self.watermark.text()
        if not text: return
        self.watermark.updateGeometry()
        self.ws_frame.updateGeometry()
        if self.ws_frame.layout(): self.ws_frame.layout().update()
        frame_rect = self.ws_frame.rect()
        margins = self.ws_frame.layout().contentsMargins() if self.ws_frame.layout() else QMargins(15, 15, 15, 15)
        controls_height = 60
        target_w = frame_rect.width() - margins.left() - margins.right() - 60
        target_h = frame_rect.height() - margins.top() - margins.bottom() - controls_height - 60
        if target_w <= 0 or target_h <= 0:
            window_rect = self.rect()
            target_w = max(200, window_rect.width() * 0.8)
            target_h = max(100, window_rect.height() * 0.5)
            if target_w <= 0 or target_h <= 0: target_w = 800; target_h = 400
        ref_size = WATERMARK_REF_SIZE
        font = QFont("Segoe UI", ref_size, QFont.Bold)
        font.setPixelSize(ref_size)
        font.setKerning(False)
        metrics = QFontMetrics(font)
        rect = metrics.boundingRect(text)
        if rect.width() == 0 or rect.height() == 0: return
        scale_w = target_w / rect.width() if rect.width() > 0 else 1.0
        scale_h = target_h / rect.height() if rect.height() > 0 else 1.0
        scale = min(scale_w, scale_h)
        scale = max(WATERMARK_MIN_SCALE, min(WATERMARK_MAX_SCALE, scale))
        final_size = int(ref_size * scale)
        final_size = max(WATERMARK_MIN_SIZE, min(final_size, WATERMARK_MAX_SIZE))
        font.setPixelSize(final_size)
        self.watermark.setFont(font)
        self.watermark.setStyleSheet(f"color: rgba(255, 255, 255, 0.18); background: transparent; font-size: {final_size}px;")

    def _format_size(self, b):
        if b < 1024: return f"{b} B"
        if b < 1048576: return f"{b/1024:.1f} KB"
        return f"{b/1048576:.1f} MB"

    def _set_thumb_placeholder(self, text="Drop image here"):
        self.thumb.setText(text)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setStyleSheet(
            "background: rgba(40, 40, 40, 100); "
            "border: 2px dashed #4A85B8; "
            "border-radius: 8px; "
            "color: #E0E0E0; "
            "font-size: 16px; "
            "font-weight: 600; "
            "padding: 8px;"
        )

    def _clear_thumb_placeholder(self):
        self.thumb.setText("")
        self.thumb.setStyleSheet(
            "background: rgba(40, 40, 40, 100); "
            "border: 2px solid #555; "
            "border-radius: 8px; "
            "color: #fff;"
        )

    def _show_keyboard_shortcuts(self):
        shortcuts_text = """
<h2 style='color: #4A85B8;'>Keyboard Shortcuts</h2>
<table style='color: #E0E0E0; border-collapse: collapse;'>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Ctrl+S</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Save / Encode message</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Ctrl+Shift+N</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Open Scratchpad</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Ctrl+Scroll</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Zoom text in/out</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Escape</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Close viewer / Cancel</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Enter</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Decode with password</td></tr>
</table>
<h3 style='color: #4A85B8; margin-top: 20px;'>Image Viewer Shortcuts</h3>
<table style='color: #E0E0E0; border-collapse: collapse;'>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>+ / -</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Zoom in/out</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>0</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Reset zoom to 100%</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>C</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Center image</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>F</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Fit to window</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Space</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Toggle fullscreen</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Mouse Wheel</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Zoom in/out</td></tr>
<tr><td style='padding: 8px; border-bottom: 1px solid #444;'><b>Drag</b></td><td style='padding: 8px; border-bottom: 1px solid #444;'>Pan image</td></tr>
</table>
"""
        msg = QMessageBox(self)
        msg.setWindowTitle("Keyboard Shortcuts")
        msg.setTextFormat(Qt.RichText)
        msg.setText(shortcuts_text)
        msg.setStandardButtons(QMessageBox.Ok)
        msg.setStyleSheet("QMessageBox { background-color: #1a1a1a; } QLabel { color: #E0E0E0; } QPushButton { background-color: #366B93; color: white; border: none; padding: 8px 16px; border-radius: 4px; } QPushButton:hover { background-color: #4A85B8; }")
        msg.exec_()

    def _extract_metadata(self, path):
        if not path or not os.path.exists(path): return "<i>No image loaded</i>"
        try:
            img = Image.open(path)
            exif = img.getexif()
            lines = [
                f"<b>File:</b> {os.path.basename(path)}",
                f"<b>Size:</b> {self._format_size(os.path.getsize(path))}",
                f"<b>Dimensions:</b> {img.width} × {img.height} px",
                f"<b>Mode:</b> {img.mode}",
                f"<b>Format:</b> {img.format or 'Unknown'}",
                f"<b>Capacity:</b> {self._format_size(self.available_capacity_bits // 8)} ({(self.available_capacity_bits // 8):,} chars)",
                "<hr style='border-color:#444'>",
                "<b>EXIF / Metadata:</b>"
            ]
            if exif:
                for tag_id, val in exif.items():
                    try:
                        tag_name = html.escape(str(ExifTags.TAGS.get(tag_id, str(tag_id))))
                        v = html.escape(str(val))
                        lines.append(f"• {tag_name}: {v[:60]}{'...' if len(v) > 60 else ''}")
                    except Exception as e:
                        logger.debug(f"Skipping unreadable EXIF tag {tag_id}: {e}")
                        continue
            else:
                lines.append("• No EXIF data found.")
            return "<br>".join(lines)
        except Exception as e:
            return f"<i>Error: {str(e)}</i>"

    def _init_ui(self):
        self.setWindowTitle(f"Stegano {VERSION}")
        self.setStyleSheet(APP_STYLESHEET)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.resize(850, 650)
        cw = QWidget()
        cw.setStyleSheet("background:transparent")
        self.setCentralWidget(cw)
        ml = QVBoxLayout(cw)
        ml.setContentsMargins(0, 0, 0, 0)
        self.container = QWidget(cw)
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("background:transparent")
        self.container.resize(self.size())
        self._setup_bg(self.container)
        self.save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        self.save_shortcut.activated.connect(self._handle_save_shortcut)
        self.scratchpad_shortcut = QShortcut(QKeySequence("Ctrl+Shift+N"), self)
        self.scratchpad_shortcut.setContext(Qt.ApplicationShortcut)
        self.scratchpad_shortcut.activated.connect(self._open_scratchpad)
        tf = QFrame()
        tf.setObjectName("TitleBar")
        tl = QHBoxLayout(tf)
        tl.setContentsMargins(10, 6, 10, 6)
        title_label = QLabel(f"Stegano {VERSION}", objectName="TitleText")
        tl.addWidget(title_label)
        tl.addStretch()
        self.music_mute_btn = QPushButton(
            "🔇 Music" if self._is_muted else "🎵 Music"
        )
        self.music_mute_btn.setFixedHeight(34)
        self.music_mute_btn.setStyleSheet("QPushButton { background-color: #4A85B8; color: white; border: 1px solid #366B93; border-radius: 4px; font-size: 13px; font-weight: bold; padding: 0 12px; } QPushButton:hover { background-color: #5A9AC8; } QPushButton:pressed { background-color: #3A6B98; }")
        self.music_mute_btn.clicked.connect(self._toggle_mute)
        self._register_tooltip(self.music_mute_btn, "Click to mute/unmute background music")
        tl.addWidget(self.music_mute_btn)
        self.mus_vol = QSlider(Qt.Horizontal)
        self.mus_vol.setFixedWidth(100)
        self.mus_vol.setRange(0, 100)
        self.mus_vol.setValue(
            0 if self._is_muted else self._audio_defaults["music_volume"]
        )
        self.mus_vol.valueChanged.connect(self._on_slider_changed)
        tl.addWidget(self.mus_vol)
        self._register_tooltip(self.mus_vol, "Drag to adjust music volume")
        self.mus_vol_label = QLabel(
            f"{self.mus_vol.value()}%",
            styleSheet="color:#ccc; min-width:35px; margin-left:5px;",
        )
        tl.addWidget(self.mus_vol_label)
        self._register_tooltip(self.mus_vol_label, "Current music volume level")
        self.sfx_btn = QPushButton(
            "🔊 SFX" if self.audio.sfx_enabled else "🔇 SFX"
        )
        self.sfx_btn.setFixedHeight(34)
        self.sfx_btn.setStyleSheet("QPushButton { background-color: #4A85B8; color: white; border: 1px solid #366B93; border-radius: 4px; font-size: 13px; font-weight: bold; padding: 0 12px; } QPushButton:hover { background-color: #5A9AC8; } QPushButton:pressed { background-color: #3A6B98; }")
        self.sfx_btn.clicked.connect(self._toggle_sfx)
        self._register_tooltip(self.sfx_btn, "Click to mute/unmute sound effects")
        tl.addWidget(self.sfx_btn)
        self.help_btn = QPushButton("?")
        self.help_btn.setObjectName("HelpBtn")
        self.help_btn.setFixedWidth(28)
        self.help_btn.setFixedHeight(28)
        self.help_btn.clicked.connect(self._toggle_help_mode)
        tl.addWidget(self.help_btn)
        self._register_tooltip(self.help_btn, "Toggle help tooltips. When active, hover over any element for an explanation.")
        self.shortcuts_btn = QPushButton("⌨")
        self.shortcuts_btn.setObjectName("HelpBtn")
        self.shortcuts_btn.setFixedWidth(28)
        self.shortcuts_btn.setFixedHeight(28)
        self.shortcuts_btn.clicked.connect(self._show_keyboard_shortcuts)
        tl.addWidget(self.shortcuts_btn)
        self._register_tooltip(self.shortcuts_btn, "Show keyboard shortcuts help")
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setObjectName("HelpBtn")
        self.settings_btn.setFixedWidth(28)
        self.settings_btn.setFixedHeight(28)
        self.settings_btn.clicked.connect(self._open_settings)
        tl.addWidget(self.settings_btn)
        self._register_tooltip(self.settings_btn, "Open Settings")
        self.scratchpad_btn = QPushButton("✎")
        self.scratchpad_btn.setObjectName("HelpBtn")
        self.scratchpad_btn.setFixedWidth(28)
        self.scratchpad_btn.setFixedHeight(28)
        self.scratchpad_btn.clicked.connect(self._open_scratchpad)
        tl.addWidget(self.scratchpad_btn)
        self._register_tooltip(
            self.scratchpad_btn,
            "Open Scratchpad (Ctrl+Shift+N)",
        )
        self.undo_btn = QPushButton("↶")
        self.undo_btn.setObjectName("HelpBtn")
        self.undo_btn.setFixedWidth(28)
        self.undo_btn.setFixedHeight(28)
        self.undo_btn.setEnabled(False)
        tl.addWidget(self.undo_btn)
        self._register_tooltip(self.undo_btn, "Undo (Ctrl+Z)")
        self.redo_btn = QPushButton("↷")
        self.redo_btn.setObjectName("HelpBtn")
        self.redo_btn.setFixedWidth(28)
        self.redo_btn.setFixedHeight(28)
        self.redo_btn.setEnabled(False)
        tl.addWidget(self.redo_btn)
        self._register_tooltip(self.redo_btn, "Redo (Ctrl+Y)")
        tl.addSpacing(10)
        self.clock_label = QLabel("00:00:00")
        self.clock_label.setStyleSheet("color:#ccc; font-family: 'Consolas', 'Courier New', monospace; font-size: 13px; min-width: 66px;")
        tl.addWidget(self.clock_label)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_clock()
        tl.addSpacing(10)
        self.min_btn = QPushButton("─")
        self.min_btn.setObjectName("HelpBtn")
        self.min_btn.setFixedWidth(28)
        self.min_btn.setFixedHeight(28)
        self.min_btn.clicked.connect(self.showMinimized)
        tl.addWidget(self.min_btn)
        self._register_tooltip(self.min_btn, "Minimize the application window")
        cb = QPushButton("✕")
        cb.setObjectName("CloseBtn")
        cb.clicked.connect(self.close)
        tl.addWidget(cb)
        self._register_tooltip(cb, "Close the application")
        ml.addWidget(tf)
        self.title_bar = tf
        ip = QFrame()
        ip.setObjectName("Card")
        il = QHBoxLayout(ip)
        il.setContentsMargins(15, 15, 15, 15)
        self.meta_frame = QFrame()
        self.meta_frame.setObjectName("Card")
        meta_layout = QVBoxLayout(self.meta_frame)
        meta_layout.setContentsMargins(10, 10, 10, 10)
        meta_header = QHBoxLayout()
        meta_title = QLabel("Image Metadata")
        meta_title.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.meta_toggle_btn = QPushButton("▼")
        self.meta_toggle_btn.setObjectName("MetaToggleBtn")
        self.meta_toggle_btn.clicked.connect(self._toggle_metadata_panel)
        self._register_tooltip(self.meta_toggle_btn, "Toggle metadata panel visibility")
        meta_header.addWidget(meta_title)
        meta_header.addStretch()
        meta_header.addWidget(self.meta_toggle_btn)
        meta_layout.addLayout(meta_header)
        self.meta_content = QWidget()
        meta_content_layout = QVBoxLayout(self.meta_content)
        self.meta_display = QTextEdit()
        self.meta_display.setReadOnly(True)
        self.meta_display.setHtml("<i>No image loaded</i>")
        self.meta_display.setStyleSheet(f"background: rgba(20,20,20,80); border: 1px solid rgba(80,80,80,100); border-radius: 4px; color: #ccc; font-family: monospace; font-size: {self.meta_font_size}px; padding: 8px;")
        meta_content_layout.addWidget(self.meta_display)
        self._register_tooltip(self.meta_display, "Shows file information, dimensions, capacity, and EXIF data for the loaded image.")
        meta_layout.addWidget(self.meta_content)
        il.addWidget(self.meta_frame, 2)
        self.thumb = QLabel()
        self.thumb.setFixedSize(256, 256)
        self._set_thumb_placeholder("Drop image here")
        il.addWidget(self.thumb)
        self._register_tooltip(self.thumb, "Preview of the loaded image. Click to view full size. Double-click to load a new image. You can also drag-and-drop an image here.")
        self.thumb.setCursor(Qt.PointingHandCursor)
        self.thumb.installEventFilter(self)
        self.thumb.setContextMenuPolicy(Qt.CustomContextMenu)
        self.thumb.customContextMenuRequested.connect(self._show_thumb_menu)
        bc = QVBoxLayout()
        self.sel_btn = QPushButton("Select Image")
        self.sel_btn.clicked.connect(self._select_image)
        bc.addWidget(self.sel_btn)
        self._register_tooltip(self.sel_btn, "Browse your computer for an image to encode or decode.")
        self.view_btn = QPushButton("View")
        self.view_btn.setEnabled(False)
        self.view_btn.clicked.connect(self._show_full_img)
        bc.addWidget(self.view_btn)
        self._register_tooltip(self.view_btn, "Open the loaded image in a zoomable full-screen viewer.")
        self.clear_reuse_btn = QPushButton("Clear for Reuse")
        self.clear_reuse_btn.setEnabled(False)
        self.clear_reuse_btn.clicked.connect(self._clear_image_for_reuse)
        bc.addWidget(self.clear_reuse_btn)
        self._register_tooltip(
            self.clear_reuse_btn,
            "Reset the RGB least-significant-bit plane in a temporary working copy without decoding or passwords. The original image file is unchanged."
        )
        il.addLayout(bc)
        ml.addWidget(ip)
        self.ws_frame = QFrame()
        self.ws_frame.setObjectName("Card")
        ws_layout = QGridLayout(self.ws_frame)
        ws_layout.setContentsMargins(15, 15, 15, 15)
        self.watermark = QLabel()
        self.watermark.setObjectName("Watermark")
        self.watermark.setAlignment(Qt.AlignCenter | Qt.AlignVCenter)
        self.watermark.setText("READY")
        self.watermark.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.watermark.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.watermark.setMinimumSize(1, 1)
        self.watermark.setMaximumSize(10000, 10000)
        self.text_area = QTextBrowser()
        self.text_area.setAcceptRichText(False)
        self.text_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.text_area.setStyleSheet(f"font-family: 'Consolas', 'Courier New', monospace; font-size: {self.text_font_size}px; background-color: transparent; border: none;")
        self.text_area.setOpenExternalLinks(False)
        self.text_area.setOpenLinks(False)
        self.text_area.setContextMenuPolicy(Qt.CustomContextMenu)
        self.text_area.customContextMenuRequested.connect(self._show_text_context_menu)
        self.text_area.setUndoRedoEnabled(True)
        self.text_area.textChanged.connect(self._update_undo_redo_buttons)
        self.text_area.textChanged.connect(self._update_counter)
        self.undo_btn.clicked.connect(self.text_area.undo)
        self.redo_btn.clicked.connect(self.text_area.redo)
        pal = self.text_area.palette()
        pal.setColor(QPalette.Link, QColor("#FFD700"))
        pal.setColor(QPalette.LinkVisited, QColor("#FFFFFF"))
        self.text_area.setPalette(pal)
        ws_layout.addWidget(self.watermark, 0, 0)
        ws_layout.addWidget(self.text_area, 0, 0)
        self.watermark.lower()
        self._register_tooltip(self.text_area, "Displays decoded messages or enter text to encode. Click text to start editing. Click links to open in browser.")
        self.meta_display.viewport().installEventFilter(self)
        self.text_area.viewport().installEventFilter(self)
        controls = QHBoxLayout()
        self.font_down = QPushButton("A-")
        self.font_down.setFixedWidth(30)
        self.font_down.clicked.connect(lambda: self._zoom_text(-FONT_STEP))
        controls.addWidget(self.font_down)
        self._register_tooltip(self.font_down, "Decrease message text size")
        self.f_lbl = QLabel(f"{self.text_font_size}px", styleSheet="color:#fff; min-width:40px;")
        controls.addWidget(self.f_lbl)
        self._register_tooltip(self.f_lbl, "Current message text size. Also adjustable with Ctrl+Scroll Wheel.")
        self.font_up = QPushButton("A+")
        self.font_up.setFixedWidth(30)
        self.font_up.clicked.connect(lambda: self._zoom_text(FONT_STEP))
        controls.addWidget(self.font_up)
        self._register_tooltip(self.font_up, "Increase message text size")
        controls.addSpacing(15)
        self.pwd_input = QLineEdit()
        self.pwd_input.setPlaceholderText("Password")
        self.pwd_input.setEchoMode(QLineEdit.Password)
        self.pwd_input.setFixedWidth(140)
        self.pwd_input.returnPressed.connect(self._on_pass1_enter)
        self.pwd_input.textChanged.connect(self._on_password_changed)
        controls.addWidget(self.pwd_input)
        self._register_tooltip(self.pwd_input, "Enter a password to decrypt the hidden message. Press Enter to apply. Leave blank for unencrypted messages. Double-click to select a saved password.")
        self.pwd_show_btn = QPushButton("👁")
        self.pwd_show_btn.setFixedWidth(30)
        self.pwd_show_btn.setCheckable(True)
        self.pwd_show_btn.clicked.connect(self._toggle_password_visibility)
        controls.addWidget(self.pwd_show_btn)
        self._register_tooltip(self.pwd_show_btn, "Show or hide the password as you type it")
        self.pwd_clear_btn = QPushButton("🗑")
        self.pwd_clear_btn.setFixedWidth(30)
        self.pwd_clear_btn.clicked.connect(self._clear_password)
        controls.addWidget(self.pwd_clear_btn)
        self._register_tooltip(self.pwd_clear_btn, "Clear the password field")
        self.pwd_memory_btn = QPushButton("🔑")
        self.pwd_memory_btn.setFixedWidth(30)
        self.pwd_memory_btn.clicked.connect(self._show_saved_passwords_dialog)
        controls.addWidget(self.pwd_memory_btn)
        self._register_tooltip(self.pwd_memory_btn, "View and manage saved passwords. Passwords are automatically saved when used.")
        self.pwd_memory_btn.hide()
        controls.addSpacing(10)
        self.pwd_input2 = QLineEdit()
        self.pwd_input2.setPlaceholderText("Pass 2")
        self.pwd_input2.setEchoMode(QLineEdit.Password)
        self.pwd_input2.setFixedWidth(110)
        self.pwd_input2.returnPressed.connect(self._on_pass2_enter)
        self.pwd_input2.textChanged.connect(self._on_pass2_changed)
        controls.addWidget(self.pwd_input2)
        self._register_tooltip(self.pwd_input2, "Optional password field. Double-click to select a saved password.")
        self.pwd_show_btn2 = QPushButton("👁")
        self.pwd_show_btn2.setFixedWidth(30)
        self.pwd_show_btn2.setCheckable(True)
        self.pwd_show_btn2.clicked.connect(lambda: self._toggle_password_field_visibility(self.pwd_input2, self.pwd_show_btn2))
        controls.addWidget(self.pwd_show_btn2)
        self._register_tooltip(self.pwd_show_btn2, "Show or hide this password as you type it")
        controls.addStretch()
        controls.addWidget(QLabel("Password:", styleSheet="color:#999; font-size:12px;"))
        controls.addWidget(self.password_strength_indicator)
        self._register_tooltip(self.password_strength_indicator, "Password strength indicator")
        controls.addSpacing(10)
        controls.addWidget(QLabel("Capacity:", styleSheet="color:#999; font-size:12px;"))
        controls.addWidget(self.capacity_progress_bar)
        controls.addWidget(self.capacity_percent_label)
        self._register_tooltip(self.capacity_progress_bar, "Capacity usage indicator")
        controls.addWidget(self.loading_spinner)
        controls.addSpacing(15)
        self.copy_btn = QPushButton("📋 Copy")
        self.copy_btn.clicked.connect(self._copy_message)
        self._retain_size_when_hidden(self.copy_btn)
        self.copy_btn.hide()
        controls.addWidget(self.copy_btn)
        self._register_tooltip(self.copy_btn, "Copy the decoded message to your clipboard.")
        self.edit_btn = QPushButton("✏️ Edit")
        self.edit_btn.clicked.connect(self._toggle_edit)
        self._retain_size_when_hidden(self.edit_btn)
        self.edit_btn.hide()
        controls.addWidget(self.edit_btn)
        self._register_tooltip(self.edit_btn, "Unlock the decoded message for editing.")
        self.save_btn = QPushButton("💾 Save")
        self.save_btn.clicked.connect(self._encode_msg)
        self._retain_size_when_hidden(self.save_btn)
        self.save_btn.hide()
        controls.addWidget(self.save_btn)
        self._register_tooltip(self.save_btn, "Encode your message into the image and save as a new file. (Ctrl+S)")
        self.cancel_btn = QPushButton("❌ Cancel")
        self.cancel_btn.clicked.connect(self._cancel_edit)
        self._retain_size_when_hidden(self.cancel_btn)
        self.cancel_btn.hide()
        controls.addWidget(self.cancel_btn)
        self._register_tooltip(self.cancel_btn, "Discard changes and return to view mode.")
        ws_layout.addLayout(controls, 1, 0)
        ml.addWidget(self.ws_frame)
        sf = QFrame()
        sf.setObjectName("Card")
        sl = QVBoxLayout(sf)
        sl.setContentsMargins(15, 8, 15, 8)
        status_row = QHBoxLayout()
        self.st_lbl = QLabel("Ready", objectName="StatusText")
        status_row.addWidget(self.st_lbl)
        self._register_tooltip(self.st_lbl, "Shows the current operation status and results.")
        status_row.addStretch()
        # No size grip: with the window now permanently locked to the
        # screen's exact size, a resize handle would be purely decorative
        # and non-functional - removed rather than left as a dead affordance.
        sl.addLayout(status_row)
        ml.addWidget(sf)
        self.move(QApplication.primaryScreen().geometry().center() - self.rect().center())
        QTimer.singleShot(200, self._update_watermark)
        # No showNormal() here - _restore_window_state() runs right after
        # this and always goes fullscreen, so calling showNormal() first
        # was a redundant step that got immediately overridden anyway.

    def _handle_save_shortcut(self):
        if self.save_btn.isVisible() and not self.worker_running:
            self._encode_msg()

    def _on_slider_changed(self, value):
        self.audio.set_music_volume(value)
        self.mus_vol_label.setText(f"{value}%")
        if value == 0:
            if not self._is_muted:
                self._is_muted = True
                self.music_mute_btn.setText("🔇 Music")
                self.audio.set_music_enabled(False)
                self._store_audio_default("music_enabled", False)
        else:
            if self._is_muted:
                self._is_muted = False
                self.music_mute_btn.setText("🎵 Music")
                self.audio.set_music_enabled(True)
                self._store_audio_default("music_enabled", True)
            self._previous_music_volume = value
            self._store_audio_default("music_volume", value)

    def _toggle_mute(self):
        self.audio.play_sfx('click')
        if self._is_muted:
            self._is_muted = False
            restore_vol = self._previous_music_volume if self._previous_music_volume > 0 else 60
            self.mus_vol.blockSignals(True)
            self.mus_vol.setValue(restore_vol)
            self.mus_vol.blockSignals(False)
            self.audio.set_music_volume(restore_vol)
            self.audio.set_music_enabled(True)
            self.mus_vol_label.setText(f"{restore_vol}%")
            self.music_mute_btn.setText("🎵 Music")
            self._store_audio_default("music_enabled", True)
            self._store_audio_default("music_volume", restore_vol)
        else:
            self._is_muted = True
            if self.mus_vol.value() > 0:
                self._previous_music_volume = self.mus_vol.value()
            self.mus_vol.blockSignals(True)
            self.mus_vol.setValue(0)
            self.mus_vol.blockSignals(False)
            self.audio.set_music_volume(0)
            self.audio.set_music_enabled(False)
            self.mus_vol_label.setText("0%")
            self.music_mute_btn.setText("🔇 Music")
            self._store_audio_default("music_enabled", False)

    def _toggle_sfx(self):
        self.audio.play_sfx('click')
        is_enabled = self.audio.toggle_sfx()
        if is_enabled: self.sfx_btn.setText("🔊 SFX")
        else: self.sfx_btn.setText("🔇 SFX")
        self._store_audio_default("sfx_enabled", is_enabled)

    def _update_clock(self):
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))

    def _copy_message(self):
        clipboard = QApplication.clipboard()
        clipboard.setText(self.text_area.toPlainText())
        self._status("Message copied to clipboard!", "success")
        self.audio.play_sfx('success')

    def _clear_password(self):
        self.audio.play_sfx('click')
        target = self._last_focused_pwd_field if self._last_focused_pwd_field in (self.pwd_input, self.pwd_input2) else self.pwd_input
        target.clear()

    def _toggle_password_visibility(self):
        self._toggle_password_field_visibility(self.pwd_input, self.pwd_show_btn)

    def _toggle_password_field_visibility(self, field, btn):
        if btn.isChecked():
            field.setEchoMode(QLineEdit.Normal)
        else:
            field.setEchoMode(QLineEdit.Password)

    def _update_password_strength_for_active_field(self):
        if self.text_area.isReadOnly():
            active_layer = self._currently_shown_layer
        else:
            active_layer = self._editing_layer
        password_field = self.pwd_input2 if active_layer == 2 else self.pwd_input
        self.password_strength_indicator.update_strength(password_field.text())

    def _on_password_changed(self, _text):
        self._handle_password_changed(1)
        self._update_password_strength_for_active_field()
        self._update_counter()

    def _estimate_encrypted_len(self, raw_len):
        return estimate_encrypted_payload_len(raw_len)

    def _clear_pass_field_highlight(self):
        if hasattr(self, 'pwd_input'): self.pwd_input.setStyleSheet("")
        if hasattr(self, 'pwd_input2'): self.pwd_input2.setStyleSheet("")

    def _update_pass_field_highlight(self):
        active_style = "border: 2px solid #FFD700;"
        if self.text_area.isReadOnly():
            active_layer = self._currently_shown_layer
        else:
            active_layer = self._editing_layer
        if active_layer == 2:
            self.pwd_input.setStyleSheet("")
            self.pwd_input2.setStyleSheet(active_style)
        else:
            self.pwd_input.setStyleSheet(active_style)
            self.pwd_input2.setStyleSheet("")
        self._update_password_strength_for_active_field()

    def _reset_dual_compose_state(self):
        self._layer2_active = False
        self._editing_layer = 1
        self._message1_buffer = ""
        self._message2_buffer = ""
        self._decoded_layer1_message = ""
        self._decoded_layer2_message = ""
        self._decoded_layer2_blob = None
        self._decoded_layer1_is_encrypted = False
        self._decoded_layer2_is_encrypted = False
        self._decoded_layer1_password = None
        self._concealed_layers.clear()
        self._layer2_decode_passwords = None
        self._edit_authorized_layers.clear()
        self._edit_password_snapshot = None
        self._currently_shown_layer = 0
        self._clear_pass_field_highlight()
        self._update_password_strength_for_active_field()

    def _restore_layer1_or_neutral(self):
        if (
            self._decoded_layer1_message
            and 1 not in self._concealed_layers
            and self._layer_password_is_current(1)
        ):
            self._currently_shown_layer = 1
            self.original_message = self._decoded_layer1_message
            self.text_area.setHtml(
                convert_links_to_html(self._decoded_layer1_message)
            )
            self.watermark.setText("DECODED")
            self.edit_btn.show()
            self.copy_btn.show()
        else:
            self._currently_shown_layer = 0
            self.original_message = ""
            self.text_area.clear()
            self.watermark.setText("")
            self.edit_btn.hide()
            self.copy_btn.hide()
        self._update_watermark()

    def _switch_to_layer(self, target):
        if self._editing_layer == target and not self.text_area.isReadOnly():
            self._update_password_strength_for_active_field()
            return
        if not self.text_area.isReadOnly():
            if self._editing_layer == 1:
                self._message1_buffer = self.text_area.toPlainText()
            else:
                self._message2_buffer = self.text_area.toPlainText()
        self._editing_layer = target
        self._currently_shown_layer = target
        if self.text_area.isReadOnly():
            shown = self._decoded_layer1_message if target == 1 else self._decoded_layer2_message
            if not shown:
                self.text_area.clear()
            elif (
                target in self._concealed_layers
                or not self._layer_password_is_current(target)
            ):
                self._concealed_layers.add(target)
                self.text_area.clear()
                if target == 1:
                    self.original_message = ""
                    self.watermark.setText("PASSWORD REQUIRED")
                    self._update_watermark()
                    self.edit_btn.hide()
                    self.copy_btn.hide()
                else:
                    self._restore_layer1_or_neutral()
            else:
                if shown:
                    self.original_message = shown
                self.text_area.setHtml(convert_links_to_html(shown))
                self.watermark.setText("DECODED")
                self._update_watermark()
                self.edit_btn.show()
                self.copy_btn.show()
        else:
            if target not in self._edit_authorized_layers:
                self.text_area.clear()
            else:
                if target == 1:
                    if not self._message1_buffer and self._decoded_layer1_message:
                        self._message1_buffer = self._decoded_layer1_message
                elif not self._message2_buffer and self._decoded_layer2_message:
                    self._message2_buffer = self._decoded_layer2_message
                self.text_area.setPlainText(
                    self._message1_buffer if target == 1 else self._message2_buffer
                )
        self._update_pass_field_highlight()
        self._update_counter()

    def _on_pass2_changed(self, _text):
        self._handle_password_changed(2)
        self._update_password_strength_for_active_field()
        self._update_counter()

    def _layer_password_is_current(self, layer):
        if layer == 1:
            if not self._decoded_layer1_message:
                return False
            return (
                not self._decoded_layer1_is_encrypted
                or self.pwd_input.text() == self._decoded_layer1_password
            )
        if not self._decoded_layer2_message:
            return False
        if not self._decoded_layer2_is_encrypted:
            return True
        return self._layer2_decode_passwords == (
            self.pwd_input.text(),
            self.pwd_input2.text(),
        )

    def _handle_password_changed(self, _layer):
        if not self.text_area.isReadOnly():
            return

        if (
            self._decoded_layer1_is_encrypted
            and self._decoded_layer1_message
            and self.pwd_input.text() != self._decoded_layer1_password
            and 1 not in self._concealed_layers
        ):
            self._concealed_layers.add(1)
            if self._decoded_layer2_message:
                self._concealed_layers.add(2)
            self._currently_shown_layer = 0
            self.original_message = ""
            self.text_area.clear()
            self.watermark.setText("PASSWORD REQUIRED")
            self._update_watermark()
            self.edit_btn.hide()
            self.copy_btn.hide()
            self.save_btn.hide()
            self.cancel_btn.hide()
            self._status(
                "Message hidden. Re-enter Pass 1 and decode it; then choose Edit to change the password.",
                "warning",
            )
        elif (
            2 not in self._concealed_layers
            and self._decoded_layer2_is_encrypted
            and self._decoded_layer2_message
            and self._layer2_decode_passwords
            != (self.pwd_input.text(), self.pwd_input2.text())
        ):
            self._concealed_layers.add(2)
            if self._currently_shown_layer == 2:
                self._restore_layer1_or_neutral()
            self._status(
                "Message hidden. Re-enter the correct password to reveal it again.",
                "warning",
            )

    def _on_pass2_enter(self):
        if self.worker_running:
            return
        # If in decode-display mode (text_area is read-only and layer >= 1)
        if self.text_area.isReadOnly() and self._currently_shown_layer >= 1:
            self._attempt_decode()
        # If in encode mode (text_area is not read-only)
        elif not self.text_area.isReadOnly():
            if not self.pwd_input.text():
                self._status('Enter Pass 1 to encode.', 'error')
            elif self.pwd_input2.text():
                # Do nothing, encoding happens via Save button
                pass
        # Otherwise, return
        else:
            return

    def _on_pass1_enter(self):
        if self.worker_running:
            return
        if self.text_area.isReadOnly():
            if getattr(self, '_loaded_image_has_message', True) and not self.original_message and not self.pwd_input.text().strip():
                self._status("Enter a password first.", "error")
                return
            self._attempt_decode()
    def _attempt_decode(self):
        if self.worker_running: return
        if not self.current_image_path or not os.path.exists(self.current_image_path): 
            self._status("No image loaded", "error")
            return
        self.audio.play_sfx('click')
        pass1 = self.pwd_input.text()
        pass2 = self.pwd_input2.text()
        self._set_worker(True)
        self.decoderWorker = DecodeWorker(self.current_image_path, self.delimiter, pass1, pass2)
        self.decoderWorker.decoding_finished.connect(lambda msg, enc, layer, l1msg, fmt: self._on_decode_result(msg, enc, layer, pass1, pass2, l1msg, fmt))
        self.decoderWorker.error.connect(self._on_decode_error)
        self.decoderWorker.start()

    def _on_decode_result(self, msg, is_encrypted, layer, pass1, pass2, layer1_msg, fmt="none"):
        self._set_worker(False)
        if msg and layer > 0:
            self._loaded_image_format = fmt
            self.original_message = msg
            if fmt == "dual":
                self._decoded_layer2_blob = extract_dual_layer2_blob(self.current_image_path, self.delimiter)
            else:
                self._decoded_layer2_blob = None
            self._decoded_layer1_message = layer1_msg
            if layer == 2:
                self._decoded_layer2_message = msg
                self._decoded_layer2_is_encrypted = bool(is_encrypted)
                self._decoded_layer1_is_encrypted = bool(
                    self._loaded_image_is_encrypted
                )
                self._decoded_layer1_password = (
                    pass1 if self._decoded_layer1_is_encrypted else None
                )
                self._layer2_decode_passwords = (pass1, pass2)
                self._concealed_layers.discard(2)
            elif fmt != "dual":
                self._decoded_layer2_message = ""
                self._decoded_layer2_is_encrypted = False
                self._layer2_decode_passwords = None
            if layer == 1:
                self._decoded_layer1_is_encrypted = bool(is_encrypted)
                self._decoded_layer1_password = (
                    pass1 if self._decoded_layer1_is_encrypted else None
                )
                self._concealed_layers.discard(1)
            else:
                self._concealed_layers.discard(1)
            self._edit_authorized_layers.clear()
            self._currently_shown_layer = layer
            shown = msg
            self.watermark.setText("DECODED")
            self._update_watermark()
            self.text_area.setHtml(convert_links_to_html(shown))
            self.text_area.setReadOnly(True)
            self.edit_btn.show()
            self.copy_btn.show()
            self.save_btn.hide()
            self.cancel_btn.hide()
            if pass1:
                self._save_password_to_list(pass1)
            if pass2 and layer == 2:
                self._save_password_to_list(pass2)
            if pass1 and not is_encrypted and layer == 1: self._status("Message found (Unencrypted). Password ignored.", "info")
            elif is_encrypted: self._status("Message decrypted successfully.", "success")
            else: self._status("Message found.", "success")
            self.audio.play_sfx('success')
            self._update_counter()
            self._update_pass_field_highlight()
        else:
            if not self.original_message:
                self.text_area.clear()
                if not getattr(self, '_loaded_image_has_message', True):
                    self.original_message = ""
                    self._decoded_layer1_message = ""
                    self._decoded_layer2_message = ""
                    self._decoded_layer1_is_encrypted = False
                    self._decoded_layer2_is_encrypted = False
                    self._decoded_layer1_password = None
                    self._concealed_layers.clear()
                    self._layer2_decode_passwords = None
                    self._edit_authorized_layers.clear()
                    self._currently_shown_layer = 0
                    self.watermark.setText("ENCODE")
                    self._update_watermark()
                    self.text_area.setReadOnly(False)
                    self.text_area.setFocus()
                    self.edit_btn.hide()
                    self.copy_btn.hide()
                    self.save_btn.show()
                    self.cancel_btn.show()
                    self._status("No message found in this image.", "error")
                else:
                    self.text_area.setReadOnly(True)
                    self.watermark.setText("PASSWORD REQUIRED")
                    self._update_watermark()
                    self.edit_btn.hide()
                    self.copy_btn.hide()
                    self.save_btn.hide()
                    self.cancel_btn.hide()
                    self._status("Incorrect password or no message found.", "error")
            else:
                self._status("Incorrect password or no message found.", "error")

    def _on_decode_error(self, e):
        self._set_worker(False)
        self._status(f"Error: {e}", "error")

    def eventFilter(self, obj, event):
        if hasattr(self, 'pwd_input') and hasattr(self, 'pwd_input2') and obj in (self.pwd_input, self.pwd_input2):
            if event.type() == QEvent.FocusIn or (
                event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton
            ):
                self._last_focused_pwd_field = obj
                if obj is self.pwd_input:
                    self._switch_to_layer(1)
                    if not self.text_area.isReadOnly():
                        self._update_pass_field_highlight()
                elif obj is self.pwd_input2:
                    if not self.text_area.isReadOnly():
                        self._layer2_active = True
                    self._switch_to_layer(2)
                    if not self.text_area.isReadOnly():
                        self._update_pass_field_highlight()
            elif event.type() == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
                self.audio.play_sfx('click')
                self._last_focused_pwd_field = obj
                self._show_saved_passwords_dialog()
                return True
        if self.help_mode_active and obj in self._tooltip_map:
            if event.type() == QEvent.Enter:
                self.help_tooltip.setText(self._tooltip_map[obj])
                self._position_tooltip(obj)
                self.help_tooltip.show()
            elif event.type() == QEvent.Leave:
                self.help_tooltip.hide()
        if hasattr(self, 'thumb') and obj is self.thumb:
            if event.type() == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
                self._click_timer.stop()
                self._handle_thumb_double_click()
                return True
            elif event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._click_timer.start()
                return True
        if hasattr(self, 'text_area') and event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton and obj is self.text_area.viewport():
            if self.text_area.isReadOnly():
                pos = event.pos()
                href = self.text_area.anchorAt(pos)
                if href:
                    QDesktopServices.openUrl(QUrl(href))
                    return True
                else:
                    if hasattr(self, 'watermark') and self.watermark.text() == "DECODED":
                        self._enter_edit_mode(pos)
                        return True
            return False
        if event.type() == QEvent.Wheel:
            if hasattr(self, 'meta_display') and hasattr(self, 'text_area') and obj in (self.meta_display.viewport(), self.text_area.viewport()):
                if QApplication.keyboardModifiers() & Qt.ControlModifier:
                    delta = FONT_STEP if event.angleDelta().y() > 0 else -FONT_STEP
                    if obj is self.text_area.viewport(): self._zoom_text(delta)
                    else: self._zoom_meta(delta)
                    return True
        return super().eventFilter(obj, event)

    def _enter_edit_mode(self, click_pos=None):
        if self.text_area.isReadOnly():
            self._edit_password_snapshot = (
                self.pwd_input.text(),
                self.pwd_input2.text(),
            )
        self._edit_authorized_layers = {
            layer
            for layer in (1, 2)
            if layer not in self._concealed_layers
            and self._layer_password_is_current(layer)
        }
        self.audio.play_sfx('click')
        self.text_area.setReadOnly(False)
        self.watermark.setText("ENCODE")
        self._update_watermark()
        self.edit_btn.hide()
        self.copy_btn.hide()
        self.save_btn.show()
        self.cancel_btn.show()
        self.text_area.setFocus()
        if click_pos is not None:
            cursor = self.text_area.cursorForPosition(click_pos)
            self.text_area.setTextCursor(cursor)
        
        if self._currently_shown_layer == 0:
            self.pwd_input2.clear()
            self._reset_dual_compose_state()
        else:
            if self._currently_shown_layer == 1:
                self._editing_layer = 1
            else:
                self._editing_layer = 2
            self._layer2_active = True
            if not self._message1_buffer and self._decoded_layer1_message:
                self._message1_buffer = self._decoded_layer1_message
            if not self._message2_buffer and self._decoded_layer2_message:
                self._message2_buffer = self._decoded_layer2_message
            if self._editing_layer == 1:
                self._message1_buffer = self.text_area.toPlainText()
            else:
                self._message2_buffer = self.text_area.toPlainText()
        self._update_pass_field_highlight()

    def _handle_thumb_single_click(self):
        if self.current_image_path and os.path.exists(self.current_image_path): self._show_full_img()
        else: self._select_image()

    def _handle_thumb_double_click(self):
        self._select_image()

    def _show_thumb_menu(self):
        if self.worker_running:
            return
        menu = QMenu(self)
        load_action = QAction("Load Image (start fresh)", self)
        load_action.triggered.connect(self._select_image)
        menu.addAction(load_action)
        replace_action = QAction("Replace Image (keep message)", self)
        replace_action.triggered.connect(self._replace_image)
        menu.addAction(replace_action)
        show_action = QAction("Show Image", self)
        if self.current_image_path and os.path.exists(self.current_image_path):
            show_action.triggered.connect(self._show_full_img)
        else:
            show_action.triggered.connect(lambda: self._status("No image loaded", "error"))
        menu.addAction(show_action)
        menu.exec_(QCursor.pos())

    def _toggle_edit(self):
        self._enter_edit_mode()

    def _cancel_edit(self):
        self.audio.play_sfx('click')
        password_snapshot = getattr(self, "_edit_password_snapshot", None)
        if password_snapshot is not None:
            self.pwd_input.setText(password_snapshot[0])
            self.pwd_input2.setText(password_snapshot[1])
        self._edit_password_snapshot = None
        self.text_area.setReadOnly(True)
        self._handle_password_changed(self._currently_shown_layer)
        self._edit_authorized_layers.clear()
        target = self._currently_shown_layer or 1
        if target in self._concealed_layers and target == 2:
            target = 1
            self._currently_shown_layer = target
        shown = (
            self._decoded_layer1_message
            if target == 1
            else self._decoded_layer2_message
        )
        if (
            shown
            and target not in self._concealed_layers
            and self._layer_password_is_current(target)
        ):
            self.original_message = shown
            self.text_area.setHtml(convert_links_to_html(shown))
            self.watermark.setText("DECODED")
            self._update_watermark()
            self.edit_btn.show()
            self.copy_btn.show()
            self.save_btn.hide()
            self._message1_buffer = self._decoded_layer1_message or ""
            self._message2_buffer = self._decoded_layer2_message or ""
        elif (
            not self._concealed_layers
            and not self._decoded_layer1_message
            and not self._decoded_layer2_message
        ):
            self.original_message = ""
            self.text_area.clear()
            self.text_area.setReadOnly(False)
            self.watermark.setText("ENCODE")
            self._update_watermark()
            self.save_btn.show()
            self.text_area.setFocus()
        else:
            self.original_message = ""
            self.text_area.clear()
            self.text_area.setReadOnly(True)
            self.watermark.setText("PASSWORD REQUIRED")
            self._update_watermark()
            self.edit_btn.hide()
            self.copy_btn.hide()
            self.save_btn.hide()
            self.cancel_btn.hide()
        self.cancel_btn.hide()

    def _zoom_text(self, d):
        n = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, self.text_font_size + d))
        if n != self.text_font_size:
            self.text_font_size = n
            self.f_lbl.setText(f"{n}px")
            self.text_area.setStyleSheet(f"font-family: 'Consolas', 'Courier New', monospace; font-size: {n}px; background-color: transparent; border: none;")

    def _zoom_meta(self, d):
        n = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, self.meta_font_size + d))
        if n != self.meta_font_size:
            self.meta_font_size = n
            self.meta_display.setStyleSheet(f"background: rgba(20,20,20,80); border: 1px solid rgba(80,80,80,100); border-radius: 4px; color: #ccc; font-family: monospace; font-size: {n}px; padding: 8px;")

    def _show_full_img(self):
        if self.current_image_path and os.path.exists(self.current_image_path):
            try:
                if self.active_viewer and self.active_viewer.isVisible(): self.active_viewer.close()
            except RuntimeError: pass
            self.active_viewer = None
            self.active_viewer = ZoomImageViewer(self.current_image_path, self)
            self.active_viewer.show()

    def _last_directory(self, setting_name, fallback):
        directory = self.settings.value(setting_name, "")
        if not directory:
            legacy_directory = self.settings.value("lastDir", "")
            if legacy_directory and os.path.isdir(legacy_directory):
                directory = legacy_directory
                self.settings.setValue(setting_name, directory)
        return directory if directory and os.path.isdir(directory) else fallback

    def _select_image(self):
        if self.worker_running: return
        self.audio.play_sfx('click')
        initial_dir = self._last_directory("loadLastDir", images_dir())
        p, _ = QFileDialog.getOpenFileName(self, "Select Image", initial_dir, "Images (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.webp)")
        if not p: return
        self.settings.setValue("loadLastDir", os.path.dirname(p))
        self._load_image(p)

    def _replace_image(self):
        if self.worker_running: return
        self.audio.play_sfx('click')
        initial_dir = self._last_directory("loadLastDir", images_dir())
        p, _ = QFileDialog.getOpenFileName(self, "Replace Image", initial_dir, "Images (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.webp)")
        if not p: return
        self.settings.setValue("loadLastDir", os.path.dirname(p))
        self._load_image(p, carry_composition=True)

    def _load_image(self, p, carry_composition=False):
        if self.worker_running: return
        if not self._validate_image_load(p, carry_composition):
            return
        self._prepare_image_load(p, carry_composition)
        self._start_image_loading(p)
    
    def _validate_image_load(self, p, carry_composition):
        if not carry_composition and self._has_unsaved_changes():
            reply = QMessageBox.question(
                self, "Unsaved Message",
                "Loading a new image will discard the message you haven't saved yet. Continue?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return False
        is_valid, error_msg = self._validate_file_size(p)
        if not is_valid:
            self._status(error_msg, "error")
            return False
        return True
    
    def _prepare_image_load(self, p, carry_composition):
        try:
            if self.active_viewer and self.active_viewer.isVisible(): 
                self.active_viewer.close()
        except RuntimeError: 
            pass
        self.active_viewer = None
        self._pending_load_path = p
        self._carry_composition = carry_composition
    
    def _start_image_loading(self, p):
        self._set_worker(True)
        self.loaderWorker = ImageLoadWorker(p, self.delimiter)
        self.loaderWorker.loaded.connect(self._on_image_loaded)
        self.loaderWorker.error.connect(self._on_image_load_error)
        self.loaderWorker.start()

    def _on_image_loaded(self, result):
        p = self._pending_load_path
        self._set_worker(False)
        try:
            self.current_image_path = p
            self.available_capacity_bits = result['capacity_bits']
            self._loaded_image_has_message = result['has_message']
            self._loaded_image_format = result.get('format', 'none')
            self.current_image_has_alpha = result.get('has_alpha', False)
        except Exception as e:
            self._status(f"Error processing image: {str(e)}", "error")
            return
        self._cleanup_clean_cover_tempdirs()
        self._edit_password_snapshot = None
        
        carrying_composition = (
            self._has_live_composition() and self._carry_composition
        )
        if carrying_composition:
            self._status("Image loaded — your unsaved message has been carried over to this image.", "info")
            self._loaded_image_format = "none"
            self._loaded_image_has_message = False
            self._loaded_image_is_encrypted = False
            self._decoded_layer1_message = ""
            self._decoded_layer2_message = ""
            self._decoded_layer2_blob = None
            self._decoded_layer1_is_encrypted = False
            self._decoded_layer2_is_encrypted = False
            self._decoded_layer1_password = None
            self._concealed_layers.clear()
            self._layer2_decode_passwords = None
            self._edit_authorized_layers.clear()
            self._currently_shown_layer = 0
        else:
            self.pwd_input.clear()
            self.pwd_input2.clear()
            self._reset_dual_compose_state()
            self._loaded_image_is_encrypted = result['is_encrypted']
            self._decoded_layer1_message = result.get(
                'layer1_message',
                result.get('message', ""),
            )
            self._decoded_layer2_message = result.get('layer2_message', "")
            self._decoded_layer1_is_encrypted = result.get(
                'layer1_is_encrypted',
                False,
            )
            self._decoded_layer2_is_encrypted = result.get(
                'layer2_is_encrypted',
                False,
            )
            self._decoded_layer1_password = None
            self._layer2_decode_passwords = None
            self._decoded_layer2_blob = result.get('layer2_blob')
            self._message1_buffer = self._decoded_layer1_message
            self._message2_buffer = self._decoded_layer2_message
            loaded_layer = result.get('layer', 0)
            self._currently_shown_layer = loaded_layer
            self._editing_layer = loaded_layer if loaded_layer in (1, 2) else 1
            self._layer2_active = loaded_layer == 2
        
        with _SuppressStderr():
            thumb_pixmap = QPixmap(p)
        self.thumb.setPixmap(thumb_pixmap.scaled(THUMBNAIL_SIZE * 2, THUMBNAIL_SIZE * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self._clear_thumb_placeholder()
        self.view_btn.setEnabled(True)
        self.clear_reuse_btn.setEnabled(True)
        self.meta_display.setHtml(self._extract_metadata(p))
        
        # Only process embedded message if no live composition or not carrying composition
        if not carrying_composition:
            has_message = result['has_message']
            is_encrypted = result['is_encrypted']
            if has_message:
                if is_encrypted:
                    self._loaded_image_is_encrypted = True
                    self.original_message = ""
                    self.watermark.setText("PASSWORD REQUIRED")
                    self._update_watermark()
                    self.text_area.clear()
                    self.text_area.setReadOnly(True)
                    self.edit_btn.hide()
                    self.copy_btn.hide()
                    self.save_btn.hide()
                    self.cancel_btn.hide()
                    self._status("Encrypted message detected. Enter password and press Enter to decode.", "info")
                    self.pwd_input.setFocus()
                else:
                    self._loaded_image_is_encrypted = False
                    msg = result['message']
                    self.original_message = msg
                    self.watermark.setText("DECODED")
                    self._update_watermark()
                    self.text_area.setHtml(convert_links_to_html(msg))
                    self.text_area.setReadOnly(True)
                    self.edit_btn.show()
                    self.copy_btn.show()
                    self.save_btn.hide()
                    self.cancel_btn.hide()
                    self._status("Message found (unencrypted).", "success")
                    self.audio.play_sfx('success')
            else:
                self._loaded_image_is_encrypted = False
                self.original_message = ""
                self.watermark.setText("ENCODE")
                self._update_watermark()
                self.text_area.clear()
                self.text_area.setReadOnly(False)
                self.text_area.setFocus()
                self.edit_btn.hide()
                self.copy_btn.hide()
                self.save_btn.show()
                self.cancel_btn.show()
                self._status("Ready to encode", "info")
        
        self._update_counter()

    def _on_image_load_error(self, e):
        self._set_worker(False)
        self._set_thumb_placeholder("Load failed")
        self._status(f"Error loading image: {e}", "error")

    def _update_counter(self):
        if not hasattr(self, 'capacity_progress_bar'):
            return
        pass1 = self.pwd_input.text() if hasattr(self, 'pwd_input') else ""
        pass2 = self.pwd_input2.text() if hasattr(self, 'pwd_input2') else ""
        current_layer1 = self.text_area.toPlainText() if self._editing_layer == 1 else self._message1_buffer
        msg1_bytes = len(current_layer1.encode('utf-8'))
        payload1_len = self._estimate_encrypted_len(msg1_bytes) if pass1 else msg1_bytes
        if pass2:
            current_layer2 = self.text_area.toPlainText() if self._editing_layer == 2 else self._message2_buffer
            msg2_bytes = len(current_layer2.encode('utf-8'))
            payload2_len = self._estimate_encrypted_len(msg2_bytes)
            c = payload1_len + payload2_len
            overhead = len(DUAL_HEADER) + len(self.delimiter) * 2
        else:
            c = payload1_len
            overhead = len(self.magic_header) + len(self.delimiter)
        m = (self.available_capacity_bits // 8) - overhead if self.available_capacity_bits else 0
        if m > 0:
            percentage = min(100, (c / m) * 100)
            self.capacity_progress_bar.setValue(int(percentage))
            self.capacity_percent_label.setText(f"{int(percentage)}%")
            if percentage >= 100:
                self.capacity_progress_bar.setStyleSheet("QProgressBar { border: none; background-color: rgba(100, 100, 100, 0.3); border-radius: 4px; } QProgressBar::chunk { background-color: #FF4444; border-radius: 4px; }")
            elif percentage >= 80:
                self.capacity_progress_bar.setStyleSheet("QProgressBar { border: none; background-color: rgba(100, 100, 100, 0.3); border-radius: 4px; } QProgressBar::chunk { background-color: #FFA500; border-radius: 4px; }")
            else:
                self.capacity_progress_bar.setStyleSheet("QProgressBar { border: none; background-color: rgba(100, 100, 100, 0.3); border-radius: 4px; } QProgressBar::chunk { background-color: #4CAF50; border-radius: 4px; }")
        else:
            self.capacity_progress_bar.setValue(0)
            self.capacity_percent_label.setText("0%")

    def _status(self, m, t="info"):
        colors = {
            'error': '#FF4444',
            'success': '#44FF44',
            'info': '#FFFFFF',
            'warning': '#FFC857',
        }
        color = colors.get(t, '#FFFFFF')
        self.st_lbl.setText(m)
        for attr in ('_status_pulse_timer', '_status_revert_timer'):
            timer = getattr(self, attr, None)
            if timer is not None:
                timer.stop()
        if t not in ('error', 'warning'):
            self.st_lbl.setStyleSheet(f"color: {color}; font-size: 13px;")
            return
        if t == 'error':
            self.audio.play_sfx('error')
        self._status_pulse_count = 0
        self._status_pulse_timer = QTimer(self)
        self._status_pulse_timer.setInterval(120)

        def _pulse():
            self._status_pulse_count += 1
            if self._status_pulse_count > 12:
                self._status_pulse_timer.stop()
                self.st_lbl.setStyleSheet(f"color: {color}; font-size: 13px;")
                return
            if self._status_pulse_count % 2 == 1:
                self.st_lbl.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold;")
            else:
                pulse_color = '#992222' if t == 'error' else '#8A641E'
                self.st_lbl.setStyleSheet(
                    f"color: {pulse_color}; font-size: 13px;"
                )

        self._status_pulse_timer.timeout.connect(_pulse)
        self._status_pulse_timer.start()
        self._status_revert_timer = QTimer(self)
        self._status_revert_timer.setSingleShot(True)
        self._status_revert_timer.timeout.connect(
            lambda: self.st_lbl.setStyleSheet("color: #FFFFFF; font-size: 13px;"))
        self._status_revert_timer.start(4000)

    def _set_worker(self, r):
        if self.worker_running == r:
            return
        self._cleanup_workers()
        self.worker_running = r
        self.setCursor(Qt.BusyCursor if r else (Qt.WhatsThisCursor if self.help_mode_active else Qt.ArrowCursor))
        if r: self.loading_spinner.start_spinning()
        else: self.loading_spinner.stop_spinning()
        for x in (self.sel_btn, self.view_btn, self.clear_reuse_btn, self.font_down, self.font_up, self.save_btn, self.cancel_btn,
                  self.edit_btn, self.copy_btn, self.pwd_input, self.pwd_memory_btn, self.pwd_show_btn,
                  self.pwd_input2, self.pwd_show_btn2):
            if x: x.setEnabled(not r)
        if r: self._status("Processing...", "info")

    def _encode_msg(self):
        if self.worker_running: return
        if self._editing_layer == 1:
            self._message1_buffer = self.text_area.toPlainText()
        else:
            self._message2_buffer = self.text_area.toPlainText()
        m1 = self._message1_buffer
        if not m1.strip(): return self._status("Empty", "error")
        pass1 = self.pwd_input.text()
        pass2 = self.pwd_input2.text()
        m2 = self._message2_buffer
        if not m2.strip():
            m2 = ""
        layer2_rides = (
            self._loaded_image_format == "dual"
            and getattr(self, "_decoded_layer2_blob", None)
            and m2 == (getattr(self, "_decoded_layer2_message", "") or "")
            and getattr(self, "_edit_password_snapshot", None) == (pass1, pass2)
        )
        if m2 and not pass2 and not layer2_rides:
            if pass1:
                self._status("Pass 2 empty - message 2 will be protected by Pass 1.", "info")
                pass2 = pass1
            else:
                self._status("No passwords - message 2 will be stored unencrypted.", "info")
        is_dual = (self._loaded_image_format == "dual") or bool(pass2) or bool(m2)
        msg1_bytes_len = len(m1.encode('utf-8'))
        payload1_len = self._estimate_encrypted_len(msg1_bytes_len) if pass1 else msg1_bytes_len
        if is_dual:
            if layer2_rides:
                payload2_len = len(self._decoded_layer2_blob)
            else:
                msg2_bytes_len = len(m2.encode('utf-8'))
                payload2_len = self._estimate_encrypted_len(msg2_bytes_len)
            total_payload = payload1_len + payload2_len
            header_len = len(DUAL_HEADER)
            delim_overhead = len(self.delimiter) * 2
        else:
            total_payload = payload1_len
            header_len = len(self.magic_header)
            delim_overhead = len(self.delimiter)
        if (header_len + total_payload + delim_overhead) * 8 > self.available_capacity_bits:
            max_chars = (self.available_capacity_bits // 8) - (header_len + delim_overhead)
            encrypted_layers = int(bool(pass1)) + int(
                is_dual and not layer2_rides and bool(pass2 or pass1)
            )
            if encrypted_layers:
                fixed_overhead = encrypted_layers * self._estimate_encrypted_len(0)
                max_chars = max(0, ((max_chars - fixed_overhead) * 3) // 4)
            return QMessageBox.warning(self, "Capacity", f"Message exceeds capacity. Max approx {max_chars} chars total.")
        source_path = self._cleared_source_path or self.current_image_path
        if self._cleared_source_path:
            save_directory = os.path.dirname(self._cleared_source_path)
            initial_path = save_directory
        else:
            save_directory = self._last_directory("saveLastDir", output_dir())
            base = os.path.splitext(os.path.basename(source_path))[0]
            default_name = f"{base}_steganosed"
            initial_path = os.path.join(save_directory, default_name)
        try:
            os.makedirs(save_directory, exist_ok=True)
        except OSError as exc:
            self._status(f"Could not prepare Save folder: {exc}", "error")
            return
        if getattr(self, "current_image_has_alpha", False):
            filters = (
                "All Lossless Formats (*.png *.tiff *.tif);;"
                "PNG Files (*.png);;TIFF Files (*.tiff *.tif)"
            )
        else:
            filters = (
                "All Lossless Formats (*.png *.tiff *.tif *.webp);;"
                "PNG Files (*.png);;TIFF Files (*.tiff *.tif);;"
                "WebP Files (*.webp);;BMP Files (*.bmp)"
            )
        s, selected_filter = QFileDialog.getSaveFileName(self, "Save Image", initial_path, filters)
        if not s: return
        ext = os.path.splitext(s)[1].lower()
        if ext == ".png": out_fmt = "PNG"
        elif ext == ".bmp": out_fmt = "BMP"
        elif ext in [".tiff", ".tif"]: out_fmt = "TIFF"
        elif ext == ".webp": out_fmt = "WEBP"
        else:
            if "BMP" in selected_filter: out_fmt, ext = "BMP", ".bmp"
            elif "TIFF" in selected_filter: out_fmt, ext = "TIFF", ".tiff"
            elif "WebP" in selected_filter: out_fmt, ext = "WebP", ".webp"
            else: out_fmt, ext = "PNG", ".png"
            s += ext
        if _paths_are_same_file(s, source_path):
            QMessageBox.warning(
                self,
                "Choose a New File",
                "Saving over the selected source image is not allowed. "
                "Choose a different output filename.",
            )
            return
        if getattr(self, "current_image_has_alpha", False) and out_fmt in (
            "BMP",
            "WEBP",
        ):
            unsupported_format = "BMP" if out_fmt == "BMP" else "WebP"
            QMessageBox.warning(
                self,
                "Choose a Supported Format",
                f"{unsupported_format} output is not safe for images with "
                "transparency. Choose PNG or TIFF instead.",
            )
            return
        self.settings.setValue("saveLastDir", os.path.dirname(s))
        self._set_worker(True)
        self.audio.play_sfx('action')
        cover_path = self._clean_cover_path or self.current_image_path
        if is_dual and layer2_rides:
            self.encoderWorker = EncodeWorker(encode_dual_image_from_blobs, (cover_path, m1, pass1, self._decoded_layer2_blob, DUAL_HEADER, self.delimiter, s, out_fmt))
        elif is_dual:
            self.encoderWorker = EncodeWorker(encode_dual_image, (cover_path, m1, m2, s, DUAL_HEADER, self.delimiter, out_fmt, pass1, pass2))
        else:
            self.encoderWorker = EncodeWorker(encode_image, (cover_path, m1, s, self.magic_header, self.delimiter, out_fmt, pass1))
        self.encoderWorker.encoding_finished.connect(
            lambda: self._on_encode_success(
                m1,
                m2,
                s,
                pass1,
                pass2,
                is_dual,
                bool(layer2_rides),
            )
        )
        self.encoderWorker.error.connect(self._on_encode_error)
        self.encoderWorker.start()

    def _on_encode_success(
        self,
        msg,
        msg2,
        path,
        pass1,
        pass2,
        is_dual=False,
        layer2_rides=False,
    ):
        self._decoded_layer1_message = msg
        self._message1_buffer = msg
        if is_dual and layer2_rides:
            self._message2_buffer = getattr(
                self,
                "_decoded_layer2_message",
                "",
            ) or ""
        else:
            self._message2_buffer = msg2 or ""
        self._decoded_layer1_is_encrypted = bool(self.pwd_input.text())
        self._decoded_layer1_password = (
            self.pwd_input.text() if self._decoded_layer1_is_encrypted else None
        )
        self._loaded_image_is_encrypted = self._decoded_layer1_is_encrypted
        self._loaded_image_has_message = True
        self._loaded_image_format = "dual" if is_dual else "single"
        self._concealed_layers.discard(1)
        self._concealed_layers.discard(self._currently_shown_layer)
        if is_dual:
            if not layer2_rides:
                self._decoded_layer2_message = msg2 or ""
                self._decoded_layer2_is_encrypted = bool(
                    msg2 and (self.pwd_input2.text() or self.pwd_input.text())
                )
                self._layer2_decode_passwords = (
                    (self.pwd_input.text(), self.pwd_input2.text())
                    if self._decoded_layer2_is_encrypted
                    else None
                )
                self._decoded_layer2_blob = None
                self._concealed_layers.discard(2)
            elif (
                self._decoded_layer2_is_encrypted
                and self._layer2_decode_passwords
                != (self.pwd_input.text(), self.pwd_input2.text())
            ):
                self._concealed_layers.add(2)
            else:
                self._concealed_layers.discard(2)
        else:
            self._message2_buffer = ""
            self._decoded_layer2_message = ""
            self._decoded_layer2_blob = None
            self._decoded_layer2_is_encrypted = False
            self._layer2_decode_passwords = None
            self._concealed_layers.discard(2)
        self._edit_authorized_layers.clear()
        self._edit_password_snapshot = None
        layer2_is_visible = (
            is_dual
            and bool(
                (self._decoded_layer2_message or "").strip()
            )
            and 2 not in self._concealed_layers
        )
        if layer2_is_visible and self._editing_layer == 2:
            self._currently_shown_layer = 2
            self.original_message = self._decoded_layer2_message
            shown = self._decoded_layer2_message
        elif msg:
            self._currently_shown_layer = 1
            self.original_message = msg
            shown = msg
        elif layer2_is_visible:
            self._currently_shown_layer = 2
            self.original_message = self._decoded_layer2_message
            shown = self._decoded_layer2_message
        else:
            self._currently_shown_layer = 0
            self.original_message = ""
            shown = ""
        if shown:
            self.text_area.setHtml(convert_links_to_html(shown))
        else:
            self.text_area.clear()
        self.text_area.setReadOnly(True)
        self.watermark.setText(
            "DECODED"
            if shown
            else (
                "PASSWORD REQUIRED"
                if self._decoded_layer1_is_encrypted
                and self._decoded_layer1_message
                else "ENCODE"
            )
        )
        self._update_watermark()
        self.edit_btn.show()
        self.copy_btn.show()
        self.save_btn.hide()
        self.cancel_btn.hide()
        self._update_pass_field_highlight()
        self._status(f"Saved: {os.path.basename(path)}", "success")
        self._save_password_to_list(pass1)
        if pass2 != pass1:
            self._save_password_to_list(pass2)
        self.audio.play_sfx('success')
        self._animate_success()
        self._set_worker(False)

    def _on_encode_error(self, e):
        self._status(f"Error: {e}", "error")
        self._animate_error()
        self._set_worker(False)

    def _animate_success(self):
        self.watermark.setStyleSheet("color: rgba(76, 175, 80, 0.3); background: transparent; font-size: 100px;")
        QTimer.singleShot(500, lambda: self._update_watermark())

    def _animate_error(self):
        self.watermark.setStyleSheet("color: rgba(244, 67, 54, 0.3); background: transparent; font-size: 100px;")
        QTimer.singleShot(500, lambda: self._update_watermark())

if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    # Release checklist: first run seeds Documents\Stegano\Images with the
    # starter images, so the Select Image dialog opens somewhere useful.
    ensure_starter_images()

    icon_path = resource_path("STEGANO.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # In the packaged (windowed) app nothing is printed to a console, so
    # make sure any crash lands in Documents\Stegano\crash.log instead.
    sys.excepthook = lambda t, v, tb: write_crash_log(
        "".join(traceback.format_exception(t, v, tb)))

    try:
        window = SteganographyApp()
        window.show()
    except Exception:
        crash_file = write_crash_log(traceback.format_exc())
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.critical(
            None, "Stegano - startup error",
            "Stegano failed to start.\n\nDetails were written to:\n%s"
            % (crash_file or "crash.log (Documents\\Stegano)"))
        raise
    sys.exit(app.exec_())
