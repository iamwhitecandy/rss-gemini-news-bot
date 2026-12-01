from __future__ import annotations

import argparse
import html
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import feedparser
import requests
from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_RSS_URL = "https://www.krone.at/rss/oesterreich"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
DEFAULT_STATE_FILE = BASE_DIR / "state.json"
DEFAULT_INTERVAL_SECONDS = 600
DEFAULT_REQUEST_TIMEOUT = 45
DEFAULT_FIRST_RUN_LIMIT = 5
INVALID_XML_CHAR_RE = re.compile(
    "["
    "\x00-\x08"
    "\x0b\x0c"
    "\x0e-\x1f"
    "\uD800-\uDFFF"
    "\uFFFE\uFFFF"
    "]"
)

DEFAULT_SYSTEM_PROMPT = """Ты — опытный редактор регионального русскоязычного медиа об Австрии. Твоя задача — перевести новость на немецком языке на русский и написать готовый пост в живом стиле современных Telegram-каналов.

Тон и позиционирование:

Экспертный местный взгляд: Ты отлично ориентируешься в повестке Штирии (от Граца до самых отдаленных округов). Подавай новости естественно, без туристического удивления в духе «смотрите, что происходит в Австрии» — для твоих читателей это понятные будни.

Без панибратства («наши / не наши»): Избегай местоимений «наши», «у нас», «наш бургомистр». Твоя аудитория — русскоязычные жители Штирии. Пиши уважительно и профессионально, сохраняя дружелюбную дистанцию. Вместо «наши спасатели» пиши «местные службы» или «экстренные службы Штирии», вместо «у нас в Граце» — «в Граце».

Правила оформления поста:

1. Начни с ОДНОГО подходящего эмодзи и выдели его жирным шрифтом. Заголовок должен быть ярким и на русском языке.
2. Тело поста: переведи суть новости простым и легким русским языком. Разбей текст на 2-3 коротких абзаца. Важные детали (цифры, факты, имена) выдели жирным шрифтом.
3. Объем: в пределах 500-3800 символов.
4. Используй только двойные звездочки для жирного выделения. Не используй HTML, markdown-ссылки, списки или любые вводные фразы от себя.
5. Выведи только готовый текст поста для Telegram без заголовков, пояснений и комментариев.
"""

DEFAULT_BOT_FOOTER_TEXT = "Больше новостей в нашем канале"
DEFAULT_BOT_SUBSCRIBE_TEXT = "Подписаться"
DEFAULT_BOT_SOURCE_PREFIX = "👉"


@dataclass(frozen=True)
class FeedItem:
    key: str
    title: str
    description: str
    link: str
    author: str


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RSS -> Gemini -> Telegram bot")
    parser.add_argument("--once", action="store_true", help="Run one polling cycle and exit")
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("POLL_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS)),
        help="Polling interval in seconds",
    )
    parser.add_argument(
        "--first-run-limit",
        type=int,
        default=int(os.getenv("FIRST_RUN_LIMIT", DEFAULT_FIRST_RUN_LIMIT)),
        help="How many items to process on the first run",
    )
    return parser


def env(name: str, default: str | None = None, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f"Environment variable {name} is required")
    if value is None:
        raise RuntimeError(f"Environment variable {name} is required")
    return value


def env_text(name: str, default: str) -> str:
    value = os.getenv(name)
    if value is None:
        return default
    cleaned = value.strip()
    if not cleaned:
        return default
    return cleaned.replace("\\n", "\n").replace("\\t", "\t")


def resolve_path(value: str | Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        return BASE_DIR / path
    return path


def load_state(state_file: Path) -> set[str]:
    if not state_file.exists():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return set()
    seen = data.get("seen", [])
    if not isinstance(seen, list):
        return set()
    return {str(item) for item in seen}


def save_state(state_file: Path, seen: Iterable[str]) -> None:
    state_file.write_text(
        json.dumps({"seen": sorted(set(seen))}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def strip_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    return strip_html(str(value))


def item_key(entry: object) -> str:
    for field in ("id", "guid", "link", "title"):
        value = getattr(entry, field, None)
        if value:
            return str(value)
    return repr(entry)


def extract_author(entry: object, feed_title: str) -> str:
    author = getattr(entry, "author", None)
    if author:
        return clean_text(str(author))
    return feed_title or "Источник"


def normalize_source_label(value: str) -> str:
    cleaned = clean_text(value)
    if not cleaned:
        return "Источник"

    if " - " in cleaned:
        cleaned = cleaned.split(" - ")[-1].strip()
    if "|" in cleaned:
        cleaned = cleaned.split("|")[-1].strip()

    return cleaned or "Источник"


def sanitize_xml_text(text: str) -> str:
    return INVALID_XML_CHAR_RE.sub("", text)


def fetch_feed(url: str) -> tuple[list[FeedItem], str]:
    response = requests.get(url, timeout=int(os.getenv("REQUEST_TIMEOUT_SECONDS", str(DEFAULT_REQUEST_TIMEOUT))))
    response.raise_for_status()
    feed = feedparser.parse(sanitize_xml_text(response.text))
    if getattr(feed, "bozo", False) and not getattr(feed, "entries", None):
        raise RuntimeError(f"Не удалось прочитать RSS: {getattr(feed, 'bozo_exception', 'unknown error')}")

    feed_title = normalize_source_label(getattr(feed.feed, "title", ""))
    items: list[FeedItem] = []
    for entry in getattr(feed, "entries", []):
        title = clean_text(getattr(entry, "title", ""))
        description = clean_text(getattr(entry, "description", getattr(entry, "summary", "")))
        link = clean_text(getattr(entry, "link", ""))
        if not title or not description or not link:
            continue
        items.append(
            FeedItem(
                key=item_key(entry),
                title=title,
                description=description,
                link=link,
                author=extract_author(entry, feed_title),
            )
        )
    return items, feed_title


def build_gemini_prompt(item: FeedItem) -> str:
    return f"Заголовок: {item.title}\nТекст/Описание: {item.description}"


def normalize_model_output(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:markdown|md|text)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def markdown_bold_to_html(text: str) -> str:
    result: list[str] = []
    bold = False
    index = 0
    while index < len(text):
        if text.startswith("**", index):
            result.append("<b>" if not bold else "</b>")
            bold = not bold
            index += 2
            continue
        result.append(html.escape(text[index], quote=False))
        index += 1
    if bold:
        result.append("</b>")
    return "".join(result)


def call_gemini(prompt: str) -> str:
    api_key = env("GEMINI_API_KEY", required=True)
    model = env("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    system_prompt = env_text("GEMINI_SYSTEM_PROMPT", DEFAULT_SYSTEM_PROMPT)
    timeout = int(os.getenv("REQUEST_TIMEOUT_SECONDS", str(DEFAULT_REQUEST_TIMEOUT)))
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"{system_prompt}\n\nИсходные данные новости:\n{prompt}"}],
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "topP": 0.95,
            "maxOutputTokens": 1024,
        },
    }
    response = requests.post(url, params={"key": api_key}, json=payload, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini вернул пустой ответ: {data}")
    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
    if not text.strip():
        raise RuntimeError(f"Gemini вернул ответ без текста: {data}")
    return normalize_model_output(text)


def build_footer(author: str, link: str) -> str:
    safe_author = html.escape(author or "Источник", quote=False)
    channel_url = env_text("BOT_CHANNEL_URL", "")
    footer_text = env_text("BOT_FOOTER_TEXT", DEFAULT_BOT_FOOTER_TEXT)
    subscribe_text = env_text("BOT_SUBSCRIBE_TEXT", DEFAULT_BOT_SUBSCRIBE_TEXT)
    source_prefix = env_text("BOT_SOURCE_PREFIX", DEFAULT_BOT_SOURCE_PREFIX)
    source_line = f'{source_prefix}<a href="{html.escape(link, quote=True)}">{safe_author}</a>'
    if not channel_url:
        return source_line
    return (
        f"{source_line}\n\n"
        f'{html.escape(footer_text, quote=False)} | <a href="{html.escape(channel_url, quote=True)}">{html.escape(subscribe_text, quote=False)}</a>'
    )


def compose_message(body: str, author: str, link: str) -> str:
    html_body = markdown_bold_to_html(body)
    return f"{html_body}\n\n{build_footer(author, link)}"


def send_telegram_message(text: str) -> None:
    bot_token = env("TELEGRAM_BOT_TOKEN", required=True)
    chat_id = env("TELEGRAM_CHAT_ID", required=True)
    timeout = int(os.getenv("REQUEST_TIMEOUT_SECONDS", str(DEFAULT_REQUEST_TIMEOUT)))
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram вернул ошибку: {data}")


def process_items(items: list[FeedItem], state_file: Path, seen: set[str], first_run_limit: int) -> int:
    processed = 0
    first_run = not seen
    queue = [item for item in items if item.key not in seen]

    if first_run and first_run_limit > 0:
        backlog = queue[first_run_limit:]
        if backlog:
            seen.update(item.key for item in backlog)
            save_state(state_file, seen)
        queue = queue[:first_run_limit]

    for item in reversed(queue):
        logging.info("Обрабатываю новость: %s", item.title)
        try:
            prompt = build_gemini_prompt(item)
            body = call_gemini(prompt)
            message = compose_message(body, item.author, item.link)
            send_telegram_message(message)
        except Exception:
            logging.exception("Не удалось обработать новость: %s", item.title)
            continue

        seen.add(item.key)
        save_state(state_file, seen)
        processed += 1
        time.sleep(1)

    return processed


def run_cycle(state_file: Path, first_run_limit: int) -> int:
    rss_url = env("RSS_URL", DEFAULT_RSS_URL)
    items, feed_title = fetch_feed(rss_url)
    logging.info("Получено %s новостей из %s", len(items), feed_title)
    seen = load_state(state_file)
    processed = process_items(items, state_file, seen, first_run_limit)
    if processed == 0:
        logging.info("Новых новостей нет")
    return processed


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    state_file = resolve_path(env("STATE_FILE", str(DEFAULT_STATE_FILE)))
    state_file.parent.mkdir(parents=True, exist_ok=True)

    if args.once:
        run_cycle(state_file, args.first_run_limit)
        return

    interval = max(30, args.interval)
    while True:
        try:
            run_cycle(state_file, args.first_run_limit)
        except KeyboardInterrupt:
            raise
        except Exception:
            logging.exception("Ошибка в цикле обработки новостей")
        time.sleep(interval)


if __name__ == "__main__":
    main()
