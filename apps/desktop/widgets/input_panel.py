"""Message input widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget


class InputPanel(QWidget):
    message_submitted = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Напишите сообщение NOVA")
        self.send_button = QPushButton("Send")
        self.send_button.setDefault(True)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.input, stretch=1)
        layout.addWidget(self.send_button)
        self.setLayout(layout)

        self.input.returnPressed.connect(self.submit)
        self.send_button.clicked.connect(self.submit)

    def submit(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.message_submitted.emit(text)

    def set_enabled(self, enabled: bool) -> None:
        self.input.setEnabled(enabled)
        self.send_button.setEnabled(enabled)
