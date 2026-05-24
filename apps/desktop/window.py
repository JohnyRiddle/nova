"""Main NOVA desktop window."""

from __future__ import annotations

import asyncio

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from apps.desktop.widgets.chat_panel import ChatPanel
from apps.desktop.widgets.input_panel import InputPanel
from apps.desktop.widgets.status_panel import StatusPanel
from nova_core.permissions import PermissionDecision


class AsyncMessageWorker(QObject):
    completed = Signal(str)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, coroutine_factory) -> None:
        super().__init__()
        self.coroutine_factory = coroutine_factory

    @Slot()
    def run(self) -> None:
        try:
            response = asyncio.run(self.coroutine_factory())
            self.completed.emit(response)
        except Exception:
            self.failed.emit("NOVA не смогла обработать сообщение.")
        finally:
            self.finished.emit()


class MainWindow(QMainWindow):
    def __init__(self, runtime) -> None:
        super().__init__()
        self.runtime = runtime
        self.setWindowTitle("NOVA")
        self.setMinimumSize(760, 520)

        self.chat_panel = ChatPanel()
        self.input_panel = InputPanel()
        self.status_panel = StatusPanel()

        layout = QVBoxLayout()
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(self.status_panel)
        layout.addWidget(self.chat_panel, stretch=1)
        layout.addWidget(self.input_panel)

        root = QWidget()
        root.setLayout(layout)
        self.setCentralWidget(root)

        self.input_panel.message_submitted.connect(self.handle_message_submitted)
        self.status_panel.test_command_requested.connect(self.handle_test_command)
        self.tray_mode_enabled = False
        self._worker_thread: QThread | None = None
        self._worker: AsyncMessageWorker | None = None

        self._refresh_voice_status("Desktop MVP")
        self.chat_panel.add_assistant_message(
            "NOVA запущена. Все сообщения маршрутизируются через AgentRuntime."
        )

    def handle_message_submitted(self, message: str) -> None:
        cleaned = message.strip()
        if not cleaned:
            return

        self.chat_panel.add_user_message(cleaned)
        self.status_panel.set_status("RuntimeClient", "routing")
        self.input_panel.set_enabled(False)
        self._start_async_worker(lambda: self.runtime.send_message(cleaned))

    def _start_async_worker(self, coroutine_factory) -> None:
        thread = QThread(self)
        worker = AsyncMessageWorker(coroutine_factory)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.completed.connect(self._handle_response_completed)
        worker.failed.connect(self._handle_response_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._clear_worker)

        self._worker_thread = thread
        self._worker = worker
        thread.start()

    @Slot(str)
    def _handle_response_completed(self, response: str) -> None:
        self.chat_panel.add_assistant_message(response)
        self.input_panel.set_enabled(True)
        self._refresh_voice_status("Сообщение обработано")

    @Slot(str)
    def _handle_response_failed(self, message: str) -> None:
        self.chat_panel.add_system_message(message)
        self.input_panel.set_enabled(True)
        self._refresh_voice_status("Ошибка")

    @Slot()
    def _clear_worker(self) -> None:
        self._worker_thread = None
        self._worker = None

    def handle_test_command(self) -> None:
        decision = self.runtime.run_test_command_check()
        if decision is PermissionDecision.REQUIRE_CONFIRMATION:
            self.status_panel.set_status("Требуется подтверждение", "HIGH risk")
            self.chat_panel.add_system_message(
                "Тестовая команда прошла permission check: требуется подтверждение."
            )
        elif decision is PermissionDecision.ALLOW:
            self.status_panel.set_status("Разрешено", "Permission check")
            self.chat_panel.add_system_message("Тестовая команда разрешена, но не выполняется.")
        else:
            self.status_panel.set_status("Отклонено", "Permission check")
            self.chat_panel.add_system_message("Тестовая команда отклонена.")

    def set_voice_enabled(self, enabled: bool) -> None:
        actual = self.runtime.set_voice_enabled(enabled)
        self._refresh_voice_status("Voice enabled" if actual else "Voice disabled")

    def _refresh_voice_status(self, status: str) -> None:
        voice = "voice on" if self.runtime.voice_state.enabled else "voice off"
        output = "tts on" if self.runtime.voice_state.output_enabled else "tts off"
        memory = "memory on" if self.runtime.settings.memory.enabled else "memory off"
        runtime_detail = self._runtime_status_detail()
        self.status_panel.set_status(status, f"{runtime_detail}, {voice}, {output}, {memory}")

    def _runtime_status_detail(self) -> str:
        try:
            client_status = asyncio.run(self.runtime.get_runtime_client_status())
        except Exception:
            return "runtime unknown"
        availability = "available" if client_status.available else "unavailable"
        provider = client_status.llm.get("provider") or "unknown"
        model = client_status.llm.get("model") or "unknown"
        detail = f"runtime {client_status.mode} {availability}, llm {provider}/{model}"
        if client_status.error:
            detail = f"{detail}, {client_status.error}"
        return detail

    def closeEvent(self, event) -> None:
        if self.tray_mode_enabled:
            event.ignore()
            self.hide()
            self.runtime.audit(action="gui.window.hidden_to_tray")
            return
        super().closeEvent(event)
