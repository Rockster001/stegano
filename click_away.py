from PyQt5.QtCore import QEvent
from PyQt5.QtWidgets import QApplication, QWidget


class ClickAwayDismissMixin:
    def _init_click_away_dismissal(self):
        self._application = QApplication.instance()
        self._click_away_filter_installed = False

    def _install_click_away_filter(self):
        if self._application and not self._click_away_filter_installed:
            self._application.installEventFilter(self)
            self._click_away_filter_installed = True

    def _remove_click_away_filter(self):
        if self._application and self._click_away_filter_installed:
            self._application.removeEventFilter(self)
            self._click_away_filter_installed = False

    def _dismiss_on_click_away(self):
        self.close()

    def showEvent(self, event):
        self._install_click_away_filter()
        super().showEvent(event)

    def hideEvent(self, event):
        self._remove_click_away_filter()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._remove_click_away_filter()
        super().closeEvent(event)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and isinstance(obj, QWidget):
            widget = obj
            while widget is not None:
                if widget is self:
                    break
                widget = widget.parentWidget()
            else:
                self._dismiss_on_click_away()
                return True
        elif (
            obj is self._application
            and event.type() == QEvent.ApplicationDeactivate
        ):
            self._dismiss_on_click_away()
        return super().eventFilter(obj, event)
