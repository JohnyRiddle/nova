"""Chat/history panel widget."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTextEdit


class ChatPanel(QTextEdit):
    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setAcceptRichText(False)
        self.setPlaceholderText("История диалога")

    def add_user_message(self, message: str) -> None:
        self._append("Вы", message)

    def add_assistant_message(self, message: str) -> None:
        self._append("NOVA", message)

    def add_system_message(self, message: str) -> None:
        self._append("System", message)

    def _append(self, sender: str, message: str) -> None:
        self.append(f"{sender}: {message}")
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
