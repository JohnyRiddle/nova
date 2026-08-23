# NOVA: инструкции для Codex

## Назначение и стек

NOVA — local-first персональный AI-ассистент для Windows. Основной код написан на Python 3.11+; локальный API использует FastAPI, классический desktop-клиент — PySide6, новый desktop shell — Tauri 2, Rust, React, TypeScript и Vite. Хранилища памяти, состояния и аудита локальные и файловые.

## Перед началом работы

1. Прочитать `README.md`, `docs/PROJECT.md`, `docs/architecture.md` и `docs/CURRENT_STATE.md`.
2. Проверить `git branch --show-current`, `git status --short --branch`, `git remote -v` и tracking-ветку.
3. Считать все незакоммиченные изменения пользовательскими. Не удалять и не перезаписывать их.
4. Не выполнять `git add`, commit, push, merge, rebase, reset, checkout с перезаписью или удаление веток без отдельного запроса.

## Важные каталоги

- `nova_core/` — доменная логика: конфигурация, безопасность, permissions, LLM, агенты, задачи, память, состояние, плагины, голос и системные команды.
- `apps/local_server/` — локальный FastAPI backend и статические web/control UI.
- `apps/desktop/` — PySide6 desktop-клиент.
- `apps/desktop_shell/` — React/Vite/Tauri desktop shell; `src-tauri/` содержит Rust-часть.
- `plugins/` — локальные manifest-driven плагины и примеры.
- `tests/` — pytest-набор.
- `scripts/windows/` — проверка окружения, dev-запуск и production-сборка Windows.
- `docs/` — архитектура, состояние передачи, решения, безопасность и roadmap.
- `.nova/` и `data/` — локальные runtime-данные; в Git не добавлять.

## Установка и запуск

```powershell
python -m pip install -e ".[dev,server]"
python -m apps.local_server.main
python main.py
python -m apps.desktop.main
```

Desktop shell:

```powershell
cd apps/desktop_shell
npm ci
npm run dev
npm run tauri dev
```

Windows bootstrap:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/windows/check_environment.ps1
powershell -ExecutionPolicy Bypass -File scripts/windows/start_nova_dev.ps1
```

## Проверки

```powershell
python -m pytest
python -m compileall -q nova_core apps
cd apps/desktop_shell
npm run lint
npm run build
cargo check --manifest-path src-tauri/Cargo.toml
```

В проекте нет настроенного отдельного Python-линтера, статического type checker и системы миграций БД. Не заявлять об их успешном прохождении; отмечать такие проверки как недоступные. Production-сборка Windows: `powershell -ExecutionPolicy Bypass -File scripts/windows/build_desktop.ps1`.

## Архитектурные ограничения

- Сохранять local-first границу: cloud отключён по умолчанию, private/sensitive memory не отправляется наружу.
- Все привилегированные действия проходят через capability/permission/risk/confirmation и audit boundaries.
- Не добавлять произвольное выполнение shell-команд; системные команды остаются allowlist-only и используют `shell=False`.
- Не обходить `AgentRuntime`, `AgentOrchestrator`, `TaskGraph` и сервисные границы прямыми вызовами из UI.
- Task planning в текущем MVP детерминированный; фоновые очереди, внешняя federation и параллельное выполнение отсутствуют.
- Runtime state, memory, audit, uploads, записи голоса, snapshots и backups не должны попадать в Git.
- Не коммитить секреты. Реальные значения задаются локально через environment; в `.env.example` допустимы только безопасные примеры.
- Сохранять совместимость Python 3.11+ и локальный bind `127.0.0.1` по умолчанию.

## Критерии завершения

- Изменение минимально и соответствует текущей задаче; несвязанные проблемы не исправлены.
- Новое поведение покрыто тестами или явно объяснено, почему тест неприменим.
- Доступные pytest, frontend lint/build, Rust check и релевантные smoke-проверки выполнены в разумном объёме.
- Ошибки текущего изменения отделены от существующих ошибок окружения или рабочего дерева.
- Проверено, что diff не содержит секретов и локальных/generated-файлов.
- Обновлены релевантные документы; итоговый `git status` сообщён пользователю.

## Документация

- `docs/CURRENT_STATE.md` — переписывать как одну актуальную точку передачи, не вести журнал.
- `docs/architecture.md` — обновлять при изменении модулей, потоков или границ безопасности. Имя остаётся строчным из-за исторического tracked path и совместимости с Windows.
- `docs/DECISIONS.md` — добавлять только устойчивые архитектурные решения и их последствия.
- `docs/PROJECT.md` и `README.md` — обновлять при изменении назначения, setup, команд или пользовательских сценариев.
- Тематические документы (`security_model.md`, `permissions.md`, `memory_governance.md`, `agent_runtime.md`, `roadmap.md`) обновлять вместе с соответствующим кодом.
