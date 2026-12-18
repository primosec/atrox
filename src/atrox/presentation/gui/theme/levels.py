from __future__ import annotations

from enum import StrEnum

from atrox.domain.value_objects import ExecutionStatus, FindingSeverity, MachineState, RiskLevel
from atrox.presentation.gui.theme.palette import DARK_PALETTE


class Level(StrEnum):
    NEUTRAL = "neutral"
    ACCENT = "accent"
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    CRITICAL = "critical"


_LEVEL_COLORS: dict[Level, str] = {
    Level.NEUTRAL: DARK_PALETTE.text_secondary,
    Level.ACCENT: DARK_PALETTE.accent,
    Level.INFO: DARK_PALETTE.info,
    Level.SUCCESS: DARK_PALETTE.success,
    Level.WARNING: DARK_PALETTE.warning,
    Level.CRITICAL: DARK_PALETTE.critical,
}

_RISK_LEVELS: dict[RiskLevel, Level] = {
    RiskLevel.UNKNOWN: Level.NEUTRAL,
    RiskLevel.LOW: Level.SUCCESS,
    RiskLevel.MEDIUM: Level.WARNING,
    RiskLevel.HIGH: Level.CRITICAL,
    RiskLevel.CRITICAL: Level.CRITICAL,
}

_STATUS_LEVELS: dict[ExecutionStatus, Level] = {
    ExecutionStatus.RUNNING: Level.INFO,
    ExecutionStatus.SUCCEEDED: Level.SUCCESS,
    ExecutionStatus.FAILED: Level.CRITICAL,
    ExecutionStatus.CANCELLED: Level.WARNING,
    ExecutionStatus.TIMED_OUT: Level.WARNING,
    ExecutionStatus.REJECTED: Level.CRITICAL,
}

_SEVERITY_LEVELS: dict[FindingSeverity, Level] = {
    FindingSeverity.INFO: Level.INFO,
    FindingSeverity.WARNING: Level.WARNING,
    FindingSeverity.CRITICAL: Level.CRITICAL,
}

_MACHINE_LEVELS: dict[MachineState, Level] = {
    MachineState.RUNNING: Level.SUCCESS,
    MachineState.PAUSED: Level.WARNING,
    MachineState.SHUT_OFF: Level.NEUTRAL,
    MachineState.CRASHED: Level.CRITICAL,
    MachineState.UNKNOWN: Level.NEUTRAL,
}


def level_color(level: Level) -> str:
    return _LEVEL_COLORS[level]


def risk_level(risk: RiskLevel) -> Level:
    return _RISK_LEVELS[risk]


def status_level(status: ExecutionStatus) -> Level:
    return _STATUS_LEVELS[status]


def severity_level(severity: FindingSeverity) -> Level:
    return _SEVERITY_LEVELS[severity]


def machine_level(state: MachineState) -> Level:
    return _MACHINE_LEVELS[state]
