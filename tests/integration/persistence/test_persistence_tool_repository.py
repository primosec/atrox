from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from atrox.domain.entities import ParameterKind, ToolParameter
from atrox.domain.errors import DomainValidationError, DuplicateEntityError, EntityNotFoundError
from atrox.domain.ports import ToolQuery, UnitOfWork
from atrox.domain.value_objects import Language, OutputFormat, RiskLevel, SemanticVersion, ToolIdentifier
from atrox.infrastructure.persistence.connection import open_connection
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from tests.integration.persistence.persistence_support import make_category, make_profile, make_tool

pytestmark = pytest.mark.integration


def test_add_assigns_identifier_and_round_trips_every_field(uow: UnitOfWork) -> None:
    category = uow.categories.add(make_category())
    original = make_tool(category_id=category.id, favorite=True, notes="revisar", tags=frozenset({"Web", "recon"}))

    stored = uow.tools.add(original)
    loaded = uow.tools.get(stored.id or 0)

    assert stored.id is not None
    assert loaded == replace(original, id=stored.id, tags=frozenset({"web", "recon"}))


def test_add_rejects_entity_that_already_has_identifier(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.tools.add(make_tool(id=99))


def test_add_rejects_duplicated_source_path(uow: UnitOfWork) -> None:
    uow.tools.add(make_tool())

    with pytest.raises(DuplicateEntityError):
        uow.tools.add(make_tool(name="outro-nome", source_path=Path("/opt/tools/port-scanner")))


def test_add_rejects_unknown_category(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.tools.add(make_tool(category_id=12345))


def test_datetimes_are_normalized_to_utc(uow: UnitOfWork) -> None:
    local_time = datetime(2026, 3, 14, 9, 0, tzinfo=timezone(timedelta(hours=-3)))
    stored = uow.tools.add(make_tool(created_at=local_time))

    loaded = uow.tools.get(stored.id or 0)

    assert loaded is not None
    assert loaded.created_at == local_time
    assert loaded.created_at is not None
    assert loaded.created_at.utcoffset() == timedelta(0)


def test_naive_datetimes_are_rejected(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.tools.add(make_tool(created_at=datetime(2026, 1, 1, 12, 0)))


def test_find_by_source_returns_matching_tool(uow: UnitOfWork) -> None:
    stored = uow.tools.add(make_tool())

    assert uow.tools.find_by_source(Path("/opt/tools/port-scanner")) == stored
    assert uow.tools.find_by_source(Path("/opt/tools/missing")) is None


def test_update_persists_changes_and_replaces_tags(uow: UnitOfWork) -> None:
    stored = uow.tools.add(make_tool(tags=frozenset({"recon", "web"})))
    changed = replace(stored, description="Nova descrição", risk_level=RiskLevel.HIGH, tags=frozenset({"forense"}))

    uow.tools.update(changed)

    assert uow.tools.get(stored.id or 0) == changed
    assert uow.tools.list_tags() == ["forense"]


def test_update_requires_identifier(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.tools.update(make_tool())


def test_update_of_missing_tool_raises_not_found(uow: UnitOfWork) -> None:
    with pytest.raises(EntityNotFoundError):
        uow.tools.update(make_tool(id=404))


def test_delete_removes_tool_and_orphan_tags(uow: UnitOfWork) -> None:
    kept = uow.tools.add(make_tool("kept", tags=frozenset({"shared"})))
    removed = uow.tools.add(make_tool("removed", tags=frozenset({"shared", "only-removed"})))

    uow.tools.delete(removed.id or 0)

    assert uow.tools.get(removed.id or 0) is None
    assert uow.tools.get(kept.id or 0) is not None
    assert uow.tools.list_tags() == ["shared"]


def test_delete_of_missing_tool_raises_not_found(uow: UnitOfWork) -> None:
    with pytest.raises(EntityNotFoundError):
        uow.tools.delete(404)


def test_count_and_count_by_category(uow: UnitOfWork) -> None:
    recon = uow.categories.add(make_category("recon", "Recon"))
    forensics = uow.categories.add(make_category("forensics", "Forensics"))
    uow.tools.add(make_tool("a", category_id=recon.id))
    uow.tools.add(make_tool("b", category_id=recon.id))
    uow.tools.add(make_tool("c", category_id=forensics.id))
    uow.tools.add(make_tool("d"))

    assert uow.tools.count() == 4
    assert sorted(uow.tools.count_by_category(), key=lambda item: item[0] or 0) == [
        (None, 1),
        (recon.id, 2),
        (forensics.id, 1),
    ]


def test_list_all_orders_favorites_first_then_name(uow: UnitOfWork) -> None:
    uow.tools.add(make_tool("zeta"))
    uow.tools.add(make_tool("Alpha"))
    uow.tools.add(make_tool("omega", favorite=True))

    assert [tool.name for tool in uow.tools.list_all()] == ["omega", "Alpha", "zeta"]


class TestSearch:
    @pytest.fixture(autouse=True)
    def catalog(self, uow: UnitOfWork) -> None:
        self.recon = uow.categories.add(make_category("recon", "Recon"))
        self.forensics = uow.categories.add(make_category("forensics", "Forensics"))
        uow.tools.add(
            make_tool(
                "Análise de Memória",
                category_id=self.forensics.id,
                description="Extrai artefatos voláteis",
                language=Language.PYTHON,
                risk_level=RiskLevel.MEDIUM,
                tags=frozenset({"memory", "dfir"}),
            )
        )
        uow.tools.add(
            make_tool(
                "subdomain_finder",
                category_id=self.recon.id,
                description="Cobertura de 100% dos registros",
                language=Language.GO,
                risk_level=RiskLevel.LOW,
                tags=frozenset({"dns"}),
                favorite=True,
            )
        )
        uow.tools.add(
            make_tool(
                "legacy-shell",
                category_id=self.recon.id,
                description="Script antigo",
                language=Language.SHELL,
                risk_level=RiskLevel.HIGH,
                tags=frozenset({"dns", "legacy"}),
                enabled=False,
            )
        )

    @staticmethod
    def names(uow: UnitOfWork, query: ToolQuery) -> list[str]:
        return [tool.name for tool in uow.tools.search(query)]

    def test_empty_query_returns_everything_with_favorites_first(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery()) == ["subdomain_finder", "Análise de Memória", "legacy-shell"]

    def test_text_matches_name_ignoring_case_including_accents(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(text="ANÁLISE")) == ["Análise de Memória"]

    def test_text_matches_description(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(text="voláteis")) == ["Análise de Memória"]

    def test_text_matches_tags(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(text="DFIR")) == ["Análise de Memória"]

    def test_text_wildcards_are_literal(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(text="100%")) == ["subdomain_finder"]
        assert self.names(uow, ToolQuery(text="n_f")) == ["subdomain_finder"]
        assert self.names(uow, ToolQuery(text="%")) == ["subdomain_finder"]
        assert self.names(uow, ToolQuery(text="\\")) == []

    def test_filters_by_category(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(category_id=self.recon.id)) == ["subdomain_finder", "legacy-shell"]

    def test_filters_by_language(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(language=Language.SHELL)) == ["legacy-shell"]

    def test_filters_by_risk_level(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(risk_level=RiskLevel.MEDIUM)) == ["Análise de Memória"]

    def test_filters_by_tag_case_insensitively(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(tag="DNS")) == ["subdomain_finder", "legacy-shell"]

    def test_filters_favorites_and_enabled(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(favorites_only=True)) == ["subdomain_finder"]
        assert self.names(uow, ToolQuery(enabled_only=True)) == ["subdomain_finder", "Análise de Memória"]

    def test_combines_filters(self, uow: UnitOfWork) -> None:
        query = ToolQuery(text="s", category_id=self.recon.id, tag="legacy", enabled_only=False)
        assert self.names(uow, query) == ["legacy-shell"]

    def test_limit_and_offset_paginate(self, uow: UnitOfWork) -> None:
        assert self.names(uow, ToolQuery(limit=1, offset=1)) == ["Análise de Memória"]
        assert self.names(uow, ToolQuery(limit=0)) == []

    def test_limit_and_offset_are_clamped(self, uow: UnitOfWork) -> None:
        assert len(self.names(uow, ToolQuery(limit=10_000_000, offset=-5))) == 3


def test_manifest_fields_round_trip_and_lookup_by_identifier(uow: UnitOfWork) -> None:
    identifier = ToolIdentifier("recon.port_scanner")
    stored = uow.tools.add(
        make_tool(manifest_id=identifier, suggested_profile="host-safe", minimum_atrox_version=SemanticVersion(0, 1, 0))
    )

    loaded = uow.tools.find_by_manifest_id(identifier)

    assert loaded == stored
    assert loaded is not None
    assert loaded.suggested_profile == "host-safe"
    assert loaded.minimum_atrox_version == SemanticVersion(0, 1, 0)
    assert uow.tools.find_by_manifest_id(ToolIdentifier("recon.other")) is None


def test_tool_without_manifest_fields_round_trips_empty_values(uow: UnitOfWork) -> None:
    stored = uow.tools.add(make_tool())

    loaded = uow.tools.get(stored.id or 0)

    assert loaded is not None
    assert (loaded.manifest_id, loaded.suggested_profile, loaded.minimum_atrox_version) == (None, "", None)


def test_manifest_identifier_is_unique(uow: UnitOfWork) -> None:
    identifier = ToolIdentifier("recon.port_scanner")
    uow.tools.add(make_tool(manifest_id=identifier))

    with pytest.raises(DuplicateEntityError):
        uow.tools.add(make_tool(name="outra", manifest_id=identifier))


def test_search_matches_manifest_identifier(uow: UnitOfWork) -> None:
    uow.tools.add(make_tool(manifest_id=ToolIdentifier("recon.port_scanner")))
    uow.tools.add(make_tool(name="outra"))

    found = uow.tools.search(ToolQuery(text="recon.port"))

    assert [tool.name for tool in found] == ["port-scanner"]


def test_parameters_round_trip_in_declaration_order(uow: UnitOfWork) -> None:
    parameters = (
        ToolParameter("file", ParameterKind.FILE, label="Arquivo", flag="--file", required=True, description="Alvo"),
        ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("rápido", "completo"), default="rápido"),
        ToolParameter("count", ParameterKind.INTEGER, flag="--count", minimum=-5, maximum=5, default="-1"),
        ToolParameter("verbose", ParameterKind.FLAG, flag="--verbose", default="false"),
    )
    stored = uow.tools.add(make_tool(parameters=parameters))

    loaded = uow.tools.get(stored.id or 0)

    assert loaded is not None
    assert loaded.parameters == parameters


def test_profile_approval_time_round_trips(uow: UnitOfWork) -> None:
    profile = uow.profiles.add(make_profile())
    approved_at = datetime(2026, 12, 17, 10, 30, tzinfo=UTC)
    stored = uow.tools.add(make_tool(execution_profile_id=profile.id, profile_approved_at=approved_at))

    loaded = uow.tools.get(stored.id or 0)

    assert loaded is not None
    assert loaded.profile_approved_at == approved_at


def test_approval_time_is_ignored_when_profile_was_removed(database_path: Path) -> None:
    approved_at = datetime(2026, 12, 17, 10, 30, tzinfo=UTC)
    database = SqliteDatabaseGateway(database_path).create(None)
    with database.unit_of_work() as uow:
        profile = uow.profiles.add(make_profile())
        stored = uow.tools.add(make_tool(execution_profile_id=profile.id, profile_approved_at=approved_at))
        uow.commit()
    database.close()
    with closing(open_connection(database_path, None)) as connection:
        connection.execute("DELETE FROM execution_profiles WHERE id = ?", (profile.id,))
        connection.commit()

    reopened = SqliteDatabaseGateway(database_path).open(None)
    with reopened.unit_of_work() as uow:
        loaded = uow.tools.get(stored.id or 0)
    reopened.close()

    assert loaded is not None
    assert (loaded.execution_profile_id, loaded.profile_approved_at) == (None, None)


def test_output_format_round_trips(uow: UnitOfWork) -> None:
    stored = uow.tools.add(make_tool(output_format=OutputFormat.JSON))

    loaded = uow.tools.get(stored.id or 0)

    assert loaded is not None
    assert loaded.output_format is OutputFormat.JSON
