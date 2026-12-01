# RSS -> Gemini -> Telegram News Bot

[English](#english) | [Русский](#русский)

## English

An automated news pipeline bot that polls an RSS feed (preconfigured in `.env.example` with the Austrian `krone.at` feed, `https://www.krone.at/rss/oesterreich`), summarizes and translates articles via the Google Gemini API, and publishes formatted posts to a Telegram channel or chat.

### Features

- Periodic RSS feed polling with malformed XML character sanitization and HTML tag stripping.
- Article summarization, translation, and editorial rewriting via the Gemini REST API using a customizable system prompt.
- Safe conversion of `**bold**` spans into escaped Telegram HTML (`parse_mode="HTML"`).
- Automatic source link attribution and an optional channel subscription footer.
- Local `state.json` persistence for deduplicating published items plus initial-backfill capping via `FIRST_RUN_LIMIT`.

### Stack

- Python 3.10+
- `feedparser`, `requests`, `python-dotenv`
- Google Gemini REST API (`generateContent`), Telegram Bot API (`sendMessage`)

### Repository Structure

- `main.py` — RSS ingestion, Gemini API requests, HTML formatting, deduplication, and Telegram publishing.
- `.env.example` — configuration template (including the Austrian `krone.at` RSS feed and editorial prompt example).
- `requirements.txt` — Python dependencies.
- `start.ps1`, `start.bat`, `start.sh`, `start-alpine.sh` — bootstrap scripts that create `.venv`, install dependencies, and start the bot on Windows, Linux, and Alpine Linux.

### Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Set the required environment variables:
   - `GEMINI_API_KEY` — Google Gemini API key.
   - `TELEGRAM_BOT_TOKEN` — bot token from `@BotFather`.
   - `TELEGRAM_CHAT_ID` — target channel ID (`-100...`), `@username`, or chat ID.
3. Adjust `RSS_URL` (defaults to `https://www.krone.at/rss/oesterreich` in `.env.example`), `GEMINI_MODEL`, `GEMINI_SYSTEM_PROMPT`, `BOT_CHANNEL_URL`, and polling parameters as needed. If `BOT_CHANNEL_URL` is left unset, the subscription footer line is omitted.

### Running

Using the platform startup scripts (automatically creates `.venv` and installs dependencies):

- Windows: `.\start.ps1` or `start.bat`
- Linux: `bash start.sh`
- Alpine Linux: `sh start-alpine.sh`

Or manually:

```bash
# Single polling pass and exit
python main.py --once

# Continuous polling with custom interval and initial backfill limit
python main.py --interval 600 --first-run-limit 5
```

---

## Русский

Бот для автоматического мониторинга RSS-ленты, перевода и переработки новостей через Google Gemini API и публикации готовых постов в Telegram-канал или чат.

### Возможности

- Периодический опрос RSS-ленты с очисткой некорректных XML-символов и HTML-разметки.
- Генерация текста поста через Gemini API по настраиваемому системному промпту.
- Конвертация `**жирного**` выделения в безопасный HTML для Telegram (`parse_mode="HTML"`).
- Добавление ссылки на первоисточник и опционального футера со ссылкой на канал.
- Локальный `state.json` для дедупликации уже опубликованных записей и ограничение объёма при первом запуске (`FIRST_RUN_LIMIT`).

### Стек

- Python 3.10+
- `feedparser`, `requests`, `python-dotenv`
- Google Gemini REST API (`generateContent`), Telegram Bot API (`sendMessage`)

### Структура

- `main.py` — парсинг RSS, вызов Gemini, форматирование и отправка в Telegram.
- `.env.example` — шаблон конфигурации.
- `requirements.txt` — зависимости Python.
- `start.ps1`, `start.bat`, `start.sh`, `start-alpine.sh` — скрипты создания `.venv`, установки зависимостей и запуска под Windows, Linux и Alpine Linux.

### Настройка

1. Скопируйте `.env.example` в `.env`:
   ```bash
   cp .env.example .env
   ```
2. Заполните обязательные переменные:
   - `GEMINI_API_KEY` — API-ключ Google Gemini.
   - `TELEGRAM_BOT_TOKEN` — токен бота от `@BotFather`.
   - `TELEGRAM_CHAT_ID` — ID канала (`-100...`), `@username` или ID чата.
3. При необходимости настройте `RSS_URL`, `GEMINI_MODEL`, `GEMINI_SYSTEM_PROMPT`, `BOT_CHANNEL_URL` и параметры интервала опроса. Если `BOT_CHANNEL_URL` не задан, строка подписки в футере не добавляется.

### Запуск

Через скрипты запуска (автоматически создадут `.venv` и поставят зависимости):

- Windows: `.\start.ps1` или `start.bat`
- Linux: `bash start.sh`
- Alpine Linux: `sh start-alpine.sh`

Вручную:

```bash
# Один цикл проверки и выход
python main.py --once

# Непрерывный опрос с заданным интервалом
python main.py --interval 600 --first-run-limit 5
```
