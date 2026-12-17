from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path, PurePath
from types import MappingProxyType
from typing import Any

import pytest

from atrox.domain.entities import (
    AuditEvent,
    Category,
    ExecutionProfile,
    ExecutionRecord,
    IsolationAssessment,
    IsolationFinding,
    KdfParameters,
    LabEnvironment,
    LockoutState,
    MachineConfiguration,
    ReportReference,
    Tool,
    VaultHeader,
    WatchedDirectory,
    normalize_tag,
    normalize_tags,
)
from atrox.domain.entities.execution import MAX_OUTPUT_BYTES, MAX_TIMEOUT_SECONDS, MIN_OUTPUT_BYTES
from atrox.domain.entities.tool import MAX_NAME_LENGTH, MAX_TAGS
from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import (
    AuditEventType,
    DatabaseEncryption,
    ExecutionStatus,
    FindingSeverity,
    IsolationLevel,
    LabPurpose,
    MachineState,
)
from tests.fakes import DEFAULT_NOW

ROOT = Path("/opt/atrox/tools/scanner")


BASE_TOOL = Tool(name="scanner", root_path=ROOT)
BASE_PROFILE = ExecutionProfile(slug="host-safe", name="Host", isolation=IsolationLevel.HOST)


def _tool(**overrides: Any) -> Tool:
    return replace(BASE_TOOL, **overrides)


def _profile(**overrides: Any) -> ExecutionProfile:
    return replace(BASE_PROFILE, **overrides)


def test_tool_accepts_relative_entrypoint_inside_root() -> None:
    tool = _tool(entrypoint=PurePath("bin/run.py"))

    assert tool.entrypoint_path == ROOT / "bin" / "run.py"


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_tool_rejects_blank_name(name: str) -> None:
    with pytest.raises(DomainValidationError):
        _tool(name=name)


def test_tool_rejects_name_longer_than_limit() -> None:
    with pytest.raises(DomainValidationError):
        _tool(name="x" * (MAX_NAME_LENGTH + 1))


def test_tool_accepts_name_at_limit() -> None:
    assert _tool(name="x" * MAX_NAME_LENGTH).name == "x" * MAX_NAME_LENGTH


def test_tool_rejects_relative_root_path() -> None:
    with pytest.raises(DomainValidationError):
        _tool(root_path=Path("relative/tools"))


@pytest.mark.parametrize("entrypoint", ["/etc/passwd", "../outside.py", "bin/../../escape.sh", ".."])
def test_tool_rejects_entrypoint_outside_root(entrypoint: str) -> None:
    with pytest.raises(DomainValidationError):
        _tool(entrypoint=PurePath(entrypoint))


def test_tool_without_entrypoint_has_no_entrypoint_path() -> None:
    assert _tool().entrypoint_path is None


@pytest.mark.parametrize(
    ("entrypoint", "profile_id", "expected"),
    [(None, None, False), (PurePath("main.py"), None, False), (None, 1, False), (PurePath("main.py"), 1, True)],
)
def test_tool_is_configured_requires_entrypoint_and_profile(
    entrypoint: PurePath | None, profile_id: int | None, expected: bool
) -> None:
    assert _tool(entrypoint=entrypoint, execution_profile_id=profile_id).is_configured is expected


def test_tool_with_helpers_return_new_instances() -> None:
    tool = _tool()

    favorite = tool.with_favorite(True)
    profiled = tool.with_profile(7)
    tagged = tool.with_tags(["Web App", "recon"])

    assert not tool.favorite
    assert favorite.favorite
    assert profiled.execution_profile_id == 7
    assert tagged.tags == frozenset({"web-app", "recon"})
    assert tool.tags == frozenset()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  Recon  ", "recon"), ("Web App", "web-app"), ("v1.2_beta", "v1.2_beta"), ("9lives", "9lives")],
)
def test_normalize_tag_produces_canonical_form(raw: str, expected: str) -> None:
    assert normalize_tag(raw) == expected


@pytest.mark.parametrize("raw", ["-leading", "_under", "with/slash", "semi;colon", "a" * 41, "", "ação"])
def test_normalize_tag_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(DomainValidationError):
        normalize_tag(raw)


def test_normalize_tags_ignores_blank_and_deduplicates() -> None:
    assert normalize_tags(["Recon", "recon", " ", "", "RECON", "web"]) == frozenset({"recon", "web"})


def test_normalize_tags_rejects_more_than_limit() -> None:
    with pytest.raises(DomainValidationError):
        normalize_tags(f"tag{index}" for index in range(MAX_TAGS + 1))


def test_normalize_tags_accepts_exactly_limit() -> None:
    assert len(normalize_tags(f"tag{index}" for index in range(MAX_TAGS))) == MAX_TAGS


@pytest.mark.parametrize("slug", ["recon", "a", "web_tools", "x-1"])
def test_category_accepts_valid_slug(slug: str) -> None:
    assert Category(slug, "Nome").slug == slug


@pytest.mark.parametrize("slug", ["", "Recon", "-recon", "re con", "a" * 65, "recon!"])
def test_category_rejects_invalid_slug(slug: str) -> None:
    with pytest.raises(DomainValidationError):
        Category(slug, "Nome")


def test_category_rejects_blank_name() -> None:
    with pytest.raises(DomainValidationError):
        Category("recon", "  ")


def test_category_rejects_slug_with_trailing_newline() -> None:
    with pytest.raises(DomainValidationError):
        Category("recon\n", "Recon")


@pytest.mark.parametrize("timeout", [0, -1, MAX_TIMEOUT_SECONDS + 1])
def test_execution_profile_rejects_timeout_out_of_bounds(timeout: int) -> None:
    with pytest.raises(DomainValidationError):
        _profile(timeout_seconds=timeout)


@pytest.mark.parametrize("limit", [0, MIN_OUTPUT_BYTES - 1, MAX_OUTPUT_BYTES + 1])
def test_execution_profile_rejects_output_limit_out_of_bounds(limit: int) -> None:
    with pytest.raises(DomainValidationError):
        _profile(max_output_bytes=limit)


@pytest.mark.parametrize(("timeout", "limit"), [(1, MIN_OUTPUT_BYTES), (MAX_TIMEOUT_SECONDS, MAX_OUTPUT_BYTES)])
def test_execution_profile_accepts_limits_at_bounds(timeout: int, limit: int) -> None:
    profile = _profile(timeout_seconds=timeout, max_output_bytes=limit)

    assert (profile.timeout_seconds, profile.max_output_bytes) == (timeout, limit)


@pytest.mark.parametrize("slug", ["Host", "host_safe", "-host", "", "a" * 65])
def test_execution_profile_rejects_invalid_slug(slug: str) -> None:
    with pytest.raises(DomainValidationError):
        _profile(slug=slug)


def test_execution_profile_rejects_slug_with_trailing_newline() -> None:
    with pytest.raises(DomainValidationError):
        _profile(slug="host-safe\n")


@pytest.mark.parametrize(
    ("isolation", "enabled", "permits", "on_host"),
    [
        (IsolationLevel.NONE, True, False, False),
        (IsolationLevel.HOST, True, True, True),
        (IsolationLevel.HOST, False, False, True),
        (IsolationLevel.VM, True, True, False),
        (IsolationLevel.DISPOSABLE_VM, True, True, False),
    ],
)
def test_execution_profile_permission_flags(
    isolation: IsolationLevel, enabled: bool, permits: bool, on_host: bool
) -> None:
    profile = _profile(isolation=isolation, enabled=enabled)

    assert profile.permits_execution is permits
    assert profile.runs_on_host is on_host


def test_execution_record_duration_is_none_while_running() -> None:
    record = ExecutionRecord(tool_id=1, profile_id=1, status=ExecutionStatus.RUNNING, started_at=DEFAULT_NOW)

    assert record.duration_seconds is None


def test_execution_record_duration_measures_elapsed_seconds() -> None:
    record = ExecutionRecord(
        tool_id=1,
        profile_id=1,
        status=ExecutionStatus.SUCCEEDED,
        started_at=DEFAULT_NOW,
        finished_at=DEFAULT_NOW + timedelta(seconds=90),
    )

    assert record.duration_seconds == 90


@pytest.mark.parametrize("domain_name", ["kali", "win10-lab", "a.b_c-1", "A" * 128])
def test_lab_environment_accepts_valid_domain_names(domain_name: str) -> None:
    lab = LabEnvironment(name="Lab", purpose=LabPurpose.PENTEST, domain_name=domain_name)

    assert lab.domain_name == domain_name


@pytest.mark.parametrize("domain_name", ["", "-flag", ".hidden", "vm name", "vm;rm", "A" * 129, "vm/../x"])
def test_lab_environment_rejects_invalid_domain_names(domain_name: str) -> None:
    with pytest.raises(DomainValidationError):
        LabEnvironment(name="Lab", purpose=LabPurpose.PENTEST, domain_name=domain_name)


def test_lab_environment_rejects_blank_name() -> None:
    with pytest.raises(DomainValidationError):
        LabEnvironment(name="  ", purpose=LabPurpose.GENERAL, domain_name="kali")


def test_lab_environment_rejects_domain_name_with_trailing_newline() -> None:
    with pytest.raises(DomainValidationError):
        LabEnvironment(name="Lab", purpose=LabPurpose.GENERAL, domain_name="kali\n")


def _vault(salt: bytes) -> VaultHeader:
    return VaultHeader(
        password_hash="hash",
        key_salt=salt,
        kdf=KdfParameters(),
        encryption=DatabaseEncryption.SQLCIPHER,
        created_at=DEFAULT_NOW,
        updated_at=DEFAULT_NOW,
    )


def test_vault_header_rejects_short_salt() -> None:
    with pytest.raises(DomainValidationError):
        _vault(b"\x01" * 15)


def test_vault_header_accepts_minimum_salt() -> None:
    assert len(_vault(b"\x01" * 16).key_salt) == 16


def test_vault_header_with_lockout_updates_timestamp() -> None:
    header = _vault(b"\x01" * 32)
    later = DEFAULT_NOW + timedelta(minutes=5)

    updated = header.with_lockout(LockoutState(failed_attempts=2), later)

    assert updated.lockout.failed_attempts == 2
    assert updated.updated_at == later
    assert header.lockout.failed_attempts == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"time_cost": 0},
        {"parallelism": 0},
        {"memory_cost_kib": 31, "parallelism": 4},
        {"key_length": 16},
        {"key_length": 48},
    ],
)
def test_kdf_parameters_reject_invalid_values(overrides: dict[str, int]) -> None:
    with pytest.raises(DomainValidationError):
        KdfParameters(**overrides)


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_report_reference_rejects_invalid_title(title: str) -> None:
    with pytest.raises(DomainValidationError):
        ReportReference(title=title, path=Path("/r.md"), created_at=DEFAULT_NOW)


def test_watched_directory_requires_absolute_path() -> None:
    with pytest.raises(DomainValidationError):
        WatchedDirectory(path=Path("tools"))


def test_audit_event_details_are_read_only_copy() -> None:
    source = {"key": "value"}
    event = AuditEvent(AuditEventType.LOGOUT, DEFAULT_NOW, "msg", source)

    source["key"] = "changed"

    assert event.details["key"] == "value"
    assert isinstance(event.details, MappingProxyType)


@pytest.mark.parametrize(
    ("severities", "acceptable"),
    [
        ((), True),
        ((FindingSeverity.INFO, FindingSeverity.WARNING), True),
        ((FindingSeverity.INFO, FindingSeverity.CRITICAL), False),
    ],
)
def test_isolation_assessment_is_acceptable_without_critical_findings(
    severities: tuple[FindingSeverity, ...], acceptable: bool
) -> None:
    assessment = IsolationAssessment(
        machine=MachineConfiguration(name="vm", state=MachineState.SHUT_OFF),
        purpose=LabPurpose.GENERAL,
        findings=tuple(IsolationFinding(severity, "m") for severity in severities),
    )

    assert assessment.is_acceptable is acceptable
