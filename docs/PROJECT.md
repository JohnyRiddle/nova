# NOVA — описание проекта

## Цель

NOVA — экспериментальная local-first платформа персонального AI-ассистента для Windows. Проект объединяет локальные модели, безопасные внутренние агенты, управляемую память, голосовой ввод/вывод, локальный API и desktop-интерфейсы. Cloud-провайдеры опциональны и выключены по умолчанию.

## Текущее состояние продукта

Реализованы фундаментальные сервисы, permission и audit boundaries, LLM provider layer, голосовой pipeline, файловая память, безопасные системные команды, manifest-driven плагины, FastAPI runtime, web/control UI, PySide6-клиент и React/Tauri shell. В незакоммиченном рабочем дереве также присутствуют новые local-first model routing, internal agent orchestration, deterministic task graph, Core Memory v2 и state/backup/recovery.

Это foundation/MVP, а не готовый автономный ассистент. Нет внешней agent federation, фоновой task queue, произвольного shell, vector database, cloud memory sync, encryption backups или distributed recovery.

## Компоненты

- Python package `nova_core` содержит core domain и safety policy.
- `apps.local_server` предоставляет localhost-only API и web-интерфейсы.
- `apps.desktop` предоставляет PySide6 GUI.
- `apps.desktop_shell` — основной развиваемый React/Tauri shell.
- `plugins` содержит локальные плагины; web search реализован как plugin, не core capability.
- Runtime-данные хранятся вне Git в `NOVA_HOME` (по умолчанию `~/.nova`; Windows dev scripts используют проектную `.nova`).

## Требования

- Python 3.11+ и pip.
- Для API: optional dependency group `server`.
- Для Tauri shell: Node.js/npm, Rust/Cargo и Tauri Windows prerequisites.
- Для локальной модели: отдельно установленный Ollama и выбранная модель; NOVA не скачивает модели автоматически.
- Voice providers опциональны и могут требовать отдельные binaries, models и audio devices.

## Быстрый старт

```powershell
python -m pip install -e ".[dev,server]"
python -m pytest
python -m apps.local_server.main
```

В другом терминале:

```powershell
cd apps/desktop_shell
npm ci
npm run tauri dev
```

Полные команды и Windows scripts перечислены в `README.md` и `AGENTS.md`.

## Конфигурация и данные

Defaults находятся в `nova_core/config/default.yaml`, environment mapping — в `nova_core/config/settings.py`, безопасный перечень переменных — в `.env.example`. Репозиторий сам по себе не загружает `.env`; способ локальной загрузки environment-файла требует уточнения или внешнего launcher/tooling.

Локальные memory, audit, conversations, graph, uploads, voice recordings, snapshots и backups могут содержать персональные данные. Их нельзя синхронизировать через GitHub. Для переноса runtime-контекста нужен отдельный защищённый механизм; GitHub предназначен только для исходного кода и проектной документации.

## Навигация по документации

- `architecture.md` — обзор слоёв, потоков и ограничений (историческое имя сохранено для Windows-совместимости).
- `CURRENT_STATE.md` — текущая точка передачи между компьютерами/Codex-сессиями.
- `DECISIONS.md` — устойчивые архитектурные решения.
- `security_model.md`, `permissions.md`, `memory_governance.md` — safety и privacy.
- `roadmap.md` — исторический roadmap; часть нумерации фаз устарела и требует последующей нормализации.
