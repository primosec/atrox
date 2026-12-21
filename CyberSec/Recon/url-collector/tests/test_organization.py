from __future__ import annotations

import pytest

from url_collector.domain.categories import Category, classify
from url_collector.domain.hosts import DomainScope
from url_collector.domain.intake import Discard, UrlIntake
from url_collector.domain.interest import Interest, interests_of
from url_collector.domain.organization import organize


@pytest.mark.parametrize(
    ("path", "category"),
    [
        ("/", Category.PAGES),
        ("/sobre", Category.PAGES),
        ("/index.html", Category.PAGES),
        ("/login.php", Category.SERVER_CODE),
        ("/Default.ASPX", Category.SERVER_CODE),
        ("/static/app.min.js", Category.SCRIPTS),
        ("/static/app.js.map", Category.SCRIPTS),
        ("/style.css", Category.STYLES),
        ("/logo.svg", Category.IMAGES),
        ("/relatorio.pdf", Category.DOCUMENTS),
        ("/feed.xml", Category.DATA),
        ("/site.tar.gz", Category.ARCHIVES),
        ("/index.php.bak", Category.BACKUPS),
        ("/config.php~", Category.BACKUPS),
        ("/.index.php.swp", Category.BACKUPS),
        ("/dump.sql", Category.BACKUPS),
        ("/.env", Category.CONFIG),
        ("/.env.production", Category.CONFIG),
        ("/.htaccess", Category.CONFIG),
        ("/app/settings.yml", Category.CONFIG),
        ("/fonts/a.woff2", Category.MEDIA),
        ("/arquivo.xyz", Category.OTHER),
        ("/rel%C3%A1torio.PDF", Category.DOCUMENTS),
    ],
)
def test_categories(path: str, category: Category) -> None:
    assert classify(path) is category


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/wp-admin/", {Interest.ADMIN}),
        ("/phpmyadmin/index.php", {Interest.ADMIN}),
        ("/conta/login", {Interest.LOGIN}),
        ("/sign-in", {Interest.LOGIN}),
        ("/api/v1/users", {Interest.API}),
        ("/rest/items", {Interest.API}),
        ("/graphql", {Interest.GRAPHQL}),
        ("/swagger-ui/index.html", {Interest.API_DOCS}),
        ("/v2/api-docs", {Interest.API, Interest.API_DOCS}),
        ("/.git/config", {Interest.VERSION_CONTROL}),
        ("/.gitignore", {Interest.VERSION_CONTROL}),
        ("/.svn/entries", {Interest.VERSION_CONTROL}),
        ("/upload.php", {Interest.UPLOAD}),
        ("/server-status", {Interest.DEBUG}),
        ("/actuator/heapdump", {Interest.DEBUG}),
        ("/backup/site.zip", {Interest.BACKUP}),
        ("/blog/digital-tips", set()),
        ("/blog/the-rest-of-us", set()),
        ("/github/project", set()),
    ],
)
def test_interesting_paths(path: str, expected: set[Interest]) -> None:
    assert set(interests_of(path, classify(path))) == expected


def test_category_and_extension_interests() -> None:
    assert interests_of("/x/.env", Category.CONFIG) == (Interest.CONFIG,)
    assert interests_of("/a.php.bak", Category.BACKUPS) == (Interest.BACKUP,)
    assert interests_of("/app.js.map", Category.SCRIPTS) == (Interest.SOURCE_MAP,)
    assert interests_of("/admin/backup.sql", Category.BACKUPS) == (Interest.ADMIN, Interest.BACKUP)


def test_intake_counts_every_discard_reason() -> None:
    intake = UrlIntake(DomainScope("example.com", include_subdomains=True), max_urls=3)

    accepted = intake.add_all(
        [
            "https://example.com/a",
            "https://EXAMPLE.com:443/a#x",
            "https://other.org/",
            "ftp://example.com/",
            "https://exa mple.com/",
            "https://example.com/" + "a" * 3_000,
            "https://user:pw@www.example.com/b",
            "https://example.com/c",
            "https://example.com/d",
        ]
    )
    summary = intake.summary()

    assert accepted == 3
    assert summary.candidates == 9
    assert summary.unique == 3
    assert dict(summary.discarded) == {
        Discard.DUPLICATE: 1,
        Discard.OUT_OF_SCOPE: 1,
        Discard.REFUSED_SCHEME: 1,
        Discard.INVALID: 1,
        Discard.TOO_LONG: 1,
        Discard.OVER_LIMIT: 1,
    }
    assert summary.credentials_removed == 1
    assert summary.count(Discard.DUPLICATE) == 1


def test_intake_without_scope_keeps_every_host() -> None:
    intake = UrlIntake(None, max_urls=10)

    intake.add_all(["https://a.test/", "https://b.test/", "https://[2001:db8::1]/"])

    assert intake.summary().unique == 3


def test_ip_hosts_are_out_of_a_domain_scope() -> None:
    intake = UrlIntake(DomainScope("example.com"), max_urls=10)

    assert not intake.add("https://192.0.2.1/")
    assert intake.summary().count(Discard.OUT_OF_SCOPE) == 1


def test_organization_groups_hosts_categories_and_parameters() -> None:
    intake = UrlIntake(None, max_urls=100)
    intake.add_all(
        [
            "https://b.example.com/app.js?v=1",
            "https://a.example.com/login?next=/&token=abc",
            "https://a.example.com/admin/?id=1&token=def",
            "https://a.example.com:8443/x?id=2",
            "https://a.example.com/style.css",
        ]
    )

    organization = organize(intake.urls)

    assert organization.urls[0].startswith("https://a.example.com/")
    assert [(item.host, item.count) for item in organization.hosts] == [
        ("a.example.com", 3),
        ("a.example.com:8443", 1),
        ("b.example.com", 1),
    ]
    assert [(group.category, group.count) for group in organization.categories] == [
        (Category.PAGES, 3),
        (Category.SCRIPTS, 1),
        (Category.STYLES, 1),
    ]
    assert [(item.name, item.count, item.sensitive) for item in organization.parameters] == [
        ("id", 2, False),
        ("token", 2, True),
        ("next", 1, False),
        ("v", 1, False),
    ]
    assert [item.name for item in organization.sensitive_parameters] == ["token"]
    assert organization.masked_urls == 2
    assert {entry.url for entry in organization.interesting} == {
        "https://a.example.com/admin/?id=1&token=***",
        "https://a.example.com/login?next=/&token=***",
    }
    assert organization.interest_counts() == ((Interest.ADMIN, 1), (Interest.LOGIN, 1))
    assert all("abc" not in url and "def" not in url for url in organization.urls)
