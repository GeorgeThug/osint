# ALT Linux OSINT — Errata & CVE Analytics

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1) ![Grafana](https://img.shields.io/badge/Grafana-12-F46800) ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)

Учебный OSINT-проект: сбор, очистка и анализ открытых сведений об обновлениях и уязвимостях программных пакетов ALT Linux. Исследование охватывает 2013–2026 годы (срез на 1 декабря 2026 года).

## Результаты

| Показатель | Значение |
|---|---:|
| Уникальные бюллетени | 68 576 |
| Пакетные бюллетени PU | 53 522 |
| Уникальные валидные CVE | 46 720 |
| High + Critical | 21 892 |
| Полнота выгрузки PU | 100% |
| Валидные связи бюллетень — CVE | 344 038 |
| Доля PU с валидными CVE | 61,56% |

### Анализ бюллетеней

![Errata dashboard](docs/screenshots/errata.webp)

### Анализ CVE

![CVE dashboard](docs/screenshots/cve.webp)

![CVE by bulletin year](docs/screenshots/cve-by-year.webp)

## Архитектура

```mermaid
flowchart LR
    A[ALTRepo API] --> B[Python collector]
    B --> C[PostgreSQL]
    B --> D[Local JSON and CSV cache]
    C --> E[Grafana / SQL]
```

Сборщик идентификаторов проверяет формат ID, удаляет дубликаты, сохраняет старшую редакцию, записывает исходный JSON и SHA-256. Сборщик CVE запрашивает PU пачками по 200, сохраняет локальный кеш для повторного запуска, проверяет валидность и отделяет неизвестную критичность. SQL считает уникальные CVE; при разных известных уровнях критичности выбирается максимальный.

## Источники

- [ALT Linux Errata](https://errata.altlinux.org/ru/index/)
- [ALTRepo API / Swagger](https://rdb.altlinux.org/api/docs)
- `GET /api/errata/ids`
- `POST /api/errata/packages_updates?exclude_json=true` — документированный метод чтения.

## Воспроизведение

Требуется Docker с Compose. Команды для PowerShell; выполняются из корня репозитория. Это отдельная конфигурация для воспроизведения, не замена существующего рабочего проекта.

```powershell
Copy-Item .env.example .env
```

Задайте собственный пароль в `.env` (без публикации файла). Затем:

```powershell
docker compose up -d db
docker compose run --rm --build collector
docker compose run --rm -e CVE_SAMPLE=1 collector python collect_cve.py
docker compose run --rm collector python collect_cve.py
```

Тестовая выгрузка не изменяет таблицы CVE. Полная выгрузка обновляет таблицы исследования; кеш в `data/cve_cache` позволяет продолжить после прерывания. Запросы последовательные, пауза между новыми запросами 2 секунды, при HTTP 429 сбор прекращается. Для нового среза используйте отдельную копию кеша или очистите его после архивирования. Фактические результаты текущего API могут отличаться от исторических чисел выше. Для сохранённого списка ID можно положить файл в `data/alt_ids.json` и запустить `docker compose run --rm -e SNAPSHOT=/app/data/alt_ids.json collector`.

### Grafana

Используйте существующую Grafana, подключённую к сети Compose (по умолчанию `alt-linux-osint_default`), либо запустите демонстрационную Grafana отдельно:

```powershell
docker compose --profile demo up -d grafana
```

Демонстрационная Grafana доступна на `http://localhost:3001`; измените начальный пароль при первом входе. Добавьте PostgreSQL datasource: host `db:5432`, database `osint`, user `osint`, password из `.env`, TLS отключён только для локальной Docker-сети. Импортируйте `dashboards/errata.json` и `dashboards/cve.json`, выберите этот datasource. При появлении новых годов обновите список значений переменной year; панель прироста использует завершённые годы до 2025 включительно. SQL-запросы в `sql/` предназначены для Grafana и используют её переменные.

## Ограничения

- Год в ID — не точная дата публикации или обнаружения CVE; 2026 год неполный.
- Один CVE может встречаться в нескольких пакетах, годах и бюллетенях. Годовые количества не суммируются до общего числа уникальных CVE.
- Количество исправлений не измеряет напрямую защищённость ОС, количество атак или неисправленных уязвимостей.
- В CVE-анализ включены пакетные бюллетени PU, а не все типы. Невалидные связи исключены из основных показателей.
- Сырые ответы API, локальные настройки и рабочая инфраструктура не публикуются. Исторический агрегат сохранён в `results/study_summary.json`.

Проект использует только документированные открытые методы чтения; активное сканирование систем не проводится.
