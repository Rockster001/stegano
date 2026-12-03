from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from click_away import ClickAwayDismissMixin


AUDIO_SETTING_KEYS = {
    "music_enabled": "audio/music_enabled",
    "music_volume": "audio/music_volume",
    "sfx_enabled": "audio/sfx_enabled",
}

DEFAULT_AUDIO_SETTINGS = {
    "music_enabled": True,
    "music_volume": 60,
    "sfx_enabled": True,
}


class SettingsDialog(ClickAwayDismissMixin, QDialog):
    def __init__(
        self,
        settings,
        saved_values,
        parent=None,
        preview_callback=None,
    ):
        super().__init__(parent)
        self._init_click_away_dismissal()
        self.settings = settings
        self.saved_values = dict(saved_values)
        self.preview_callback = preview_callback
        self.setModal(False)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        defaults_group = QGroupBox("Defaults")
        defaults_layout = QFormLayout(defaults_group)

        self.music_enabled = QCheckBox("Music On")
        self.sfx_enabled = QCheckBox("SFX On")
        self.music_volume = QSlider(Qt.Horizontal)
        self.music_volume.setRange(0, 100)
        self.music_volume_label = QLabel()
        volume_layout = QHBoxLayout()
        volume_layout.addWidget(self.music_volume)
        volume_layout.addWidget(self.music_volume_label)

        defaults_layout.addRow(self.music_enabled)
        defaults_layout.addRow("Music Volume", volume_layout)
        defaults_layout.addRow(self.sfx_enabled)
        layout.addWidget(defaults_group)

        self.music_volume.valueChanged.connect(
            lambda value: self.music_volume_label.setText(f"{value}%")
        )
        self._set_values(self.saved_values)
        self.music_enabled.toggled.connect(self._preview_values)
        self.music_volume.valueChanged.connect(self._preview_values)
        self.sfx_enabled.toggled.connect(self._preview_values)

        button_layout = QHBoxLayout()
        self.reset_button = QToolButton()
        self.reset_button.setText("Reset")
        self.reset_button.setPopupMode(QToolButton.InstantPopup)
        reset_menu = QMenu(self.reset_button)
        reset_menu.addAction(
            "Restore factory settings",
            self._restore_factory_settings,
        )
        reset_menu.addAction(
            "Revert to saved settings",
            self._revert_to_saved_settings,
        )
        self.reset_button.setMenu(reset_menu)
        button_layout.addWidget(self.reset_button)
        self.help_button = QPushButton("?")
        self.help_button.setObjectName("HelpBtn")
        self.help_button.setFixedSize(28, 28)
        self.help_button.setToolTip("Show Settings help")
        self.help_button.clicked.connect(self._show_help)
        button_layout.addWidget(self.help_button)
        button_layout.addStretch()

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)

        self.save_button = QPushButton("Save Settings")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save_settings)
        button_layout.addWidget(self.save_button)
        layout.addLayout(button_layout)

    def values(self):
        return {
            "music_enabled": self.music_enabled.isChecked(),
            "music_volume": self.music_volume.value(),
            "sfx_enabled": self.sfx_enabled.isChecked(),
        }

    def _set_values(self, values):
        self.music_enabled.blockSignals(True)
        self.music_volume.blockSignals(True)
        self.sfx_enabled.blockSignals(True)
        self.music_enabled.setChecked(values["music_enabled"])
        self.music_volume.setValue(values["music_volume"])
        self.music_volume_label.setText(f"{values['music_volume']}%")
        self.sfx_enabled.setChecked(values["sfx_enabled"])
        self.music_enabled.blockSignals(False)
        self.music_volume.blockSignals(False)
        self.sfx_enabled.blockSignals(False)

    def _preview_values(self, *_):
        if self.preview_callback is not None:
            self.preview_callback(self.values())

    def _restore_factory_settings(self):
        self._set_values(DEFAULT_AUDIO_SETTINGS)
        self._preview_values()

    def _revert_to_saved_settings(self):
        self._set_values(self.saved_values)
        self._preview_values()

    def _show_help(self):
        self._remove_click_away_filter()
        try:
            QMessageBox.information(
                self,
                "Settings Help",
                "Music On/Off and SFX On/Off enable or disable those sounds. "
                "Music Volume sets the background-music level. Changes "
                "preview immediately while Settings is open. Save keeps the "
                "current values; Cancel restores the values from when "
                "Settings opened. Reset lets you preview factory defaults "
                "or the saved values.",
            )
        finally:
            if self.isVisible():
                self._install_click_away_filter()

    def _save_settings(self):
        values = self.values()
        for name, key in AUDIO_SETTING_KEYS.items():
            self.settings.setValue(key, values[name])
        self.settings.sync()
        if self.settings.status() != QSettings.NoError:
            for name, key in AUDIO_SETTING_KEYS.items():
                self.settings.setValue(key, self.saved_values[name])
            self.settings.sync()
            QMessageBox.warning(
                self,
                "Settings",
                "Settings could not be saved. Your previous settings were kept.",
            )
            return
        self.accept()
