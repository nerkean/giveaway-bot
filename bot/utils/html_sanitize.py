"""Очистка HTML из Mini App: оставляем только теги, которые понимает Telegram.

Данным из Mini App доверять нельзя, поэтому текст разбирается парсером:
неизвестные теги отбрасываются (их текст остаётся), ссылки допускаются только
http(s):// и tg://, а все незакрытые/перепутанные теги закрываются корректно.
"""
import html
import re
from html.parser import HTMLParser

ALLOWED_TAGS = {"b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "code", "pre", "tg-spoiler", "blockquote", "a"}
_SAFE_HREF = re.compile(r"^(https?://|tg://)\S+$", re.IGNORECASE)


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in ALLOWED_TAGS:
            return
        if tag == "a":
            href = (dict(attrs).get("href") or "").strip()
            if not _SAFE_HREF.match(href):
                return
            self.out.append(f'<a href="{html.escape(href, quote=True)}">')
        else:
            self.out.append(f"<{tag}>")
        self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.stack:
            return
        # Закрываем всё до нужного тега, чтобы вложенность осталась валидной.
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data: str) -> None:
        self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        self.close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_telegram_html(raw: str) -> str:
    parser = _Sanitizer()
    parser.feed(raw)
    return parser.result().strip()
