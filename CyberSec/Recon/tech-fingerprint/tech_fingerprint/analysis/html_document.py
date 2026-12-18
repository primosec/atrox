from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TypeVar

MAX_ELEMENTS = 500
MAX_ATTRIBUTE_LENGTH = 2_048
MAX_TITLE_LENGTH = 200
META_NAME_ATTRIBUTES = ("name", "property", "http-equiv")
Item = TypeVar("Item")


@dataclass(frozen=True, slots=True)
class HtmlDocument:
    title: str = ""
    meta: tuple[tuple[str, str], ...] = ()
    scripts: tuple[str, ...] = ()
    links: tuple[str, ...] = ()

    def meta_values(self, name: str) -> tuple[str, ...]:
        wanted = name.lower()
        return tuple(content for key, content in self.meta if key == wanted)


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: list[tuple[str, str]] = []
        self.scripts: list[str] = []
        self.links: list[str] = []
        self.title_parts: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name.lower(): (value or "")[:MAX_ATTRIBUTE_LENGTH] for name, value in attrs}
        if tag == "meta":
            self._add_meta(values)
        elif tag == "script" and values.get("src"):
            _append(self.scripts, values["src"])
        elif tag == "link" and values.get("href"):
            _append(self.links, values["href"])
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title and sum(map(len, self.title_parts)) < MAX_TITLE_LENGTH:
            self.title_parts.append(data)

    def _add_meta(self, values: dict[str, str]) -> None:
        name = next((values[attribute] for attribute in META_NAME_ATTRIBUTES if values.get(attribute)), "")
        if name and "content" in values:
            _append(self.meta, (name.strip().lower(), values["content"]))


def _append(bucket: list[Item], item: Item) -> None:
    if len(bucket) < MAX_ELEMENTS:
        bucket.append(item)


def parse_html(body: str) -> HtmlDocument:
    collector = _Collector()
    collector.feed(body)
    collector.close()
    title = " ".join("".join(collector.title_parts).split())[:MAX_TITLE_LENGTH]
    return HtmlDocument(title, tuple(collector.meta), tuple(collector.scripts), tuple(collector.links))
