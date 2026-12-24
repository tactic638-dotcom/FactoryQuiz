# Проверка FactoryQuiz

Сквозной прогон запускается из корня репозитория в PowerShell 7. Нужны Docker,
локальный PostgreSQL с базами `factoryquiz` и `WebCrawlerDb`, установленные
зависимости всех сервисов и локальные файлы настроек MinIO и ContentProcessor.

Перед запуском установите переменные окружения `PGPASSWORD`,
`PIPELINE_ADMIN_USER`, `PIPELINE_ADMIN_PASSWORD`, `PIPELINE_USER_USER` и
`PIPELINE_USER_PASSWORD`. Используйте отдельные аккаунты администратора
и обычного пользователя в локальной базе.

```powershell
pwsh -NoProfile -File tests/run-pipeline.ps1 -BrowserModules <путь-к-node_modules>
```

Для браузерной проверки нужны Microsoft Edge и `playwright-core` в указанной
папке. Без `-BrowserModules` запускаются серверные тесты и тест localStorage.
По умолчанию тест ищет ещё не сохранённую статью Хабра. Для прогона с
сохранённого снимка укажите `-ReplayArticleId <ID>`.
Для реальных фотографий Wikimedia Commons используйте `-Commons`.
Для совместного запуска обеих рубрик Хабр Карьеры и Wikimedia Commons
используйте `-Workers`. В этом режиме задачи исполняют отдельные процессы
Huey. С флагом `-KeepRunning` успешно проверенные процессы остаются запущены,
а их PID сохраняются в `processes.txt` рядом с журналами. Интерфейс доступен
на `http://127.0.0.1:15173`, если передан `-BrowserModules`.

Сценарий использует локальные базы и бакет, добавляет тестовые публикации
и прохождения. Периодическая публикация проверяется в отдельной временной
схеме PostgreSQL. Журналы приложений, `pipeline.log` и идентификаторы из
`result.json` сохраняются в `tests/.runs/`.
