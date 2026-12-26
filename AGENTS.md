<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

## Разработка с ограниченным контекстом

- Держать изменения минимальными и полностью решать задачу: переиспользовать имеющиеся функции и компоненты, избегать лишних зависимостей и абстракций; не сокращать проверки, безопасность, обработку ошибок и доступность. Сохранять контракт API и логику реального пилота v16.
- Использовать Graphify только локально, если он доступен и карта актуальна. Перед массовым чтением кода сделать точечный `graphify query "вопрос" --budget 1500` или `graphify def NAME`; проверять релевантные исходники и вызовы перед изменениями. Для простой правки в одном файле использовать обычный точечный поиск. Инструкция: `docs/development-ai.md`.
- Не читать и не публиковать локальные секреты, базы, журналы и сгенерированную карту. Не отправлять репозиторий внешнему Graphify MCP/сервису. Не использовать автоматические хуки. Обновлять карту после структурных изменений; сообщать о непроверенных изменениях.
- Сохранять данные v16, различать реальные показания и симуляцию. Не выполнять `docker compose down -v`. Не добавлять исключённый газовый канал и не выдавать неиспытанную физическую интеграцию за рабочую.
