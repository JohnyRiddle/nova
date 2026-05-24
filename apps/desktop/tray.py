"""System tray integration for NOVA desktop."""

from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon


class TrayController:
    def __init__(self, window) -> None:
        self.window = window
        self.window.tray_mode_enabled = QSystemTrayIcon.isSystemTrayAvailable()
        self.voice_enabled = bool(window.runtime.voice_state.enabled)

        app = QApplication.instance()
        icon = app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(QIcon(icon), window)
        self.tray.setToolTip("NOVA")

        menu = QMenu()
        self.open_action = QAction("Open NOVA", menu)
        self.voice_action = QAction("Disable voice" if self.voice_enabled else "Enable voice", menu)
        self.voice_action.setCheckable(True)
        self.voice_action.setChecked(self.voice_enabled)
        self.exit_action = QAction("Exit", menu)

        self.open_action.triggered.connect(self.open_window)
        self.voice_action.triggered.connect(self.toggle_voice)
        self.exit_action.triggered.connect(self.exit_app)

        menu.addAction(self.open_action)
        menu.addAction(self.voice_action)
        menu.addSeparator()
        menu.addAction(self.exit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._handle_activation)

    def show(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def open_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.window.runtime.audit(action="gui.tray.open_window")

    def toggle_voice(self) -> None:
        self.voice_enabled = self.voice_action.isChecked()
        self.voice_action.setText("Disable voice" if self.voice_enabled else "Enable voice")
        self.window.set_voice_enabled(self.voice_enabled)

    def exit_app(self) -> None:
        self.window.runtime.audit(action="gui.tray.exit")
        QApplication.quit()

    def _handle_activation(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_window()
