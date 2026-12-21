from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from url_collector.domain.categories import Category, classify
from url_collector.domain.interest import Interest, interests_of
from url_collector.domain.urls import CollectedUrl


@dataclass(frozen=True, slots=True)
class OrganizedUrl:
    item: CollectedUrl
    category: Category
    interests: tuple[Interest, ...] = ()

    @property
    def url(self) -> str:
        return self.item.url


@dataclass(frozen=True, slots=True)
class HostCount:
    host: str
    count: int


@dataclass(frozen=True, slots=True)
class CategoryGroup:
    category: Category
    urls: tuple[str, ...]

    @property
    def count(self) -> int:
        return len(self.urls)


@dataclass(frozen=True, slots=True)
class ParameterCount:
    name: str
    count: int
    sensitive: bool = False


@dataclass(frozen=True, slots=True)
class Organization:
    entries: tuple[OrganizedUrl, ...] = ()
    hosts: tuple[HostCount, ...] = ()
    categories: tuple[CategoryGroup, ...] = ()
    parameters: tuple[ParameterCount, ...] = ()

    @property
    def urls(self) -> tuple[str, ...]:
        return tuple(entry.url for entry in self.entries)

    @property
    def interesting(self) -> tuple[OrganizedUrl, ...]:
        return tuple(entry for entry in self.entries if entry.interests)

    @property
    def sensitive_parameters(self) -> tuple[ParameterCount, ...]:
        return tuple(parameter for parameter in self.parameters if parameter.sensitive)

    @property
    def masked_urls(self) -> int:
        return sum(1 for entry in self.entries if entry.item.masked)

    def interest_counts(self) -> tuple[tuple[Interest, int], ...]:
        counts = Counter(interest for entry in self.entries for interest in entry.interests)
        return tuple((interest, counts[interest]) for interest in Interest if counts[interest])


def organize(urls: Iterable[CollectedUrl]) -> Organization:
    entries = tuple(_entry(item) for item in sorted(urls, key=lambda item: (item.authority, item.url)))
    return Organization(
        entries=entries,
        hosts=_hosts(entries),
        categories=_categories(entries),
        parameters=_parameters(entries),
    )


def _entry(item: CollectedUrl) -> OrganizedUrl:
    category = classify(item.path)
    return OrganizedUrl(item, category, interests_of(item.path, category))


def _hosts(entries: tuple[OrganizedUrl, ...]) -> tuple[HostCount, ...]:
    counts = Counter(entry.item.authority for entry in entries)
    return tuple(HostCount(host, total) for host, total in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))


def _categories(entries: tuple[OrganizedUrl, ...]) -> tuple[CategoryGroup, ...]:
    grouped: dict[Category, list[str]] = {}
    for entry in entries:
        grouped.setdefault(entry.category, []).append(entry.url)
    return tuple(CategoryGroup(category, tuple(grouped[category])) for category in Category if category in grouped)


def _parameters(entries: tuple[OrganizedUrl, ...]) -> tuple[ParameterCount, ...]:
    counts: Counter[str] = Counter()
    sensitive: set[str] = set()
    for entry in entries:
        for parameter in entry.item.parameters:
            counts[parameter.name] += 1
            if parameter.sensitive:
                sensitive.add(parameter.name)
    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return tuple(ParameterCount(name, total, name in sensitive) for name, total in ordered)
