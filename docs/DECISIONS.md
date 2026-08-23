# Архитектурные решения

Файл фиксирует устойчивые решения, необходимые для продолжения разработки. Это не журнал задач.

## D-001: Local-first по умолчанию

- Статус: принято.
- Решение: runtime, memory, state и основные model paths работают локально; cloud является опциональным fallback и выключен по умолчанию.
- Причина: приватность, автономность и предсказуемая деградация без сети.
- Последствия: private/sensitive memory нельзя отправлять cloud provider без отдельного разрешённого design; внешние модели и модели Ollama устанавливаются отдельно.

## D-002: Привилегированные действия проходят через control plane

- Статус: принято.
- Решение: capabilities, permissions, risk classification, confirmation и audit остаются обязательной границей между запросом и side effect.
- Причина: UI, agents и plugins не должны самостоятельно расширять полномочия.
- Последствия: новые tools/commands требуют capability и тестов deny/confirm paths.

## D-003: Системные команды только по allowlist

- Статус: принято.
- Решение: произвольный shell запрещён; executable и args берутся из конфигурации, запуск — без shell interpolation.
- Причина: минимизация command injection и неожиданных side effects.
- Последствия: каждый новый action добавляется явно и проверяется отдельно.

## D-004: Детерминированное планирование задач в MVP

- Статус: принято.
- Решение: `TaskPlanner` строит проверяемый DAG по правилам, а `TaskExecutor` выполняет ready nodes последовательно.
- Причина: повторяемость, тестируемость и возможность safety review.
- Последствия: пока нет LLM-generated plans, parallel execution, background queue и external federation.

## D-005: Файловое локальное хранение

- Статус: принято для текущего MVP.
- Решение: memory, state, backups и audit используют JSON/JSONL и атомарные файловые операции там, где реализовано.
- Причина: простота, переносимость и отсутствие обязательной инфраструктуры.
- Последствия: нет DB migrations, транзакций, vector search, remote sync и encryption at rest; эти ограничения нужно учитывать до работы с критичными данными.

## D-006: GitHub синхронизирует проект, но не персональный runtime

- Статус: принято.
- Решение: в Git входят исходники, документация, manifests и lock-файлы; `.nova`, `data`, environment secrets, recordings, uploads, logs, caches, builds и IDE state исключаются.
- Причина: runtime может содержать credentials и персональный контекст.
- Последствия: перенос runtime context между компьютерами требует отдельного защищённого backup/sync design. Контекст разработки восстанавливается из `README.md`, `AGENTS.md` и `docs/CURRENT_STATE.md`.
