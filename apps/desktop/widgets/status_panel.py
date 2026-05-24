"""Status panel widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class StatusPanel(QFrame):
    test_command_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)

        self.status_label = QLabel("Готово")
        self.detail_label = QLabel("Desktop MVP")
        self.test_button = QPushButton("Test permission")

        labels = QVBoxLayout()
        labels.setContentsMargins(0, 0, 0, 0)
        labels.addWidget(self.status_label)
        labels.addWidget(self.detail_label)

        layout = QHBoxLayout()
        layout.setContentsMargins(12, 10, 12, 10)
        layout.addLayout(labels, stretch=1)
        layout.addWidget(self.test_button)
        self.setLayout(layout)

        self.test_button.clicked.connect(self.test_command_requested.emit)

    def set_status(self, status: str, detail: str = "") -> None:
        self.status_label.setText(status)
        self.detail_label.setText(detail)
