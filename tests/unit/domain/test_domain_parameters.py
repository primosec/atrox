from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from atrox.domain.entities import ParameterKind, Tool, ToolParameter, ensure_parameter_set
from atrox.domain.errors import DomainValidationError
from atrox.domain.services import bind_arguments

pytestmark = pytest.mark.unit

FILE = ToolParameter("file", ParameterKind.FILE, label="Arquivo para analisar", flag="--file", required=True)
ALGORITHM = ToolParameter(
    "algorithm", ParameterKind.CHOICE, flag="--algorithm", choices=("sha256", "sha1", "md5"), default="sha256"
)
VERBOSE = ToolParameter("verbose", ParameterKind.FLAG, flag="--verbose")
COUNT = ToolParameter("count", ParameterKind.INTEGER, flag="--count", minimum=1, maximum=10)
TARGET = ToolParameter("target", ParameterKind.TEXT, required=True)


@pytest.mark.parametrize(
    "build",
    [
        lambda: ToolParameter("File", ParameterKind.TEXT),
        lambda: ToolParameter("a" * 33, ParameterKind.TEXT),
        lambda: ToolParameter("file", ParameterKind.TEXT, flag="-f"),
        lambda: ToolParameter("file", ParameterKind.TEXT, flag="--file=x"),
        lambda: ToolParameter("file", ParameterKind.TEXT, flag="--file;rm"),
        lambda: ToolParameter("verbose", ParameterKind.FLAG),
        lambda: ToolParameter("verbose", ParameterKind.FLAG, flag="--verbose", required=True),
        lambda: ToolParameter("mode", ParameterKind.CHOICE, flag="--mode"),
        lambda: ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("a", "a")),
        lambda: ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("a\x1b",)),
        lambda: ToolParameter("mode", ParameterKind.TEXT, choices=("a",)),
        lambda: ToolParameter("count", ParameterKind.TEXT, minimum=1),
        lambda: ToolParameter("count", ParameterKind.INTEGER, minimum=5, maximum=1),
        lambda: ToolParameter("count", ParameterKind.INTEGER, flag="--count", default="abc"),
        lambda: ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("a",), default="b"),
        lambda: ToolParameter("file", ParameterKind.FILE, flag="--file", default="relativo.bin"),
        lambda: ToolParameter("file", ParameterKind.TEXT, label="x" * 81),
        lambda: ToolParameter("file", ParameterKind.TEXT, label="rótulo\nquebrado"),
    ],
)
def test_invalid_parameter_definitions_are_rejected(build: Callable[[], ToolParameter]) -> None:
    with pytest.raises(DomainValidationError):
        build()


@pytest.mark.parametrize(
    ("parameter", "raw", "expected"),
    [
        (VERBOSE, "SIM", "true"),
        (VERBOSE, "off", "false"),
        (COUNT, " 7 ", "7"),
        (ALGORITHM, "md5", "md5"),
        (FILE, "/evidencias/amostra.bin", "/evidencias/amostra.bin"),
        (FILE, "C:\\amostras\\a.bin", "C:\\amostras\\a.bin"),
        (TARGET, "10.0.0.5", "10.0.0.5"),
    ],
)
def test_values_are_normalized_per_kind(parameter: ToolParameter, raw: str, expected: str) -> None:
    assert parameter.normalize(raw) == expected


@pytest.mark.parametrize(
    ("parameter", "raw"),
    [
        (VERBOSE, "talvez"),
        (COUNT, "0"),
        (COUNT, "11"),
        (COUNT, "1e3"),
        (ALGORITHM, "SHA256"),
        (FILE, "amostra.bin"),
        (TARGET, "--exec=id"),
        (TARGET, "a\x00b"),
        (TARGET, "x" * 4_097),
    ],
)
def test_invalid_values_are_rejected(parameter: ToolParameter, raw: str) -> None:
    with pytest.raises(DomainValidationError):
        parameter.normalize(raw)


def test_flagged_values_are_rendered_as_single_argument() -> None:
    hostile = ToolParameter("note", ParameterKind.TEXT, flag="--note")

    assert hostile.render(hostile.normalize("--exec=id; rm -rf /")) == ("--note=--exec=id; rm -rf /",)
    assert VERBOSE.render("true") == ("--verbose",)
    assert VERBOSE.render("false") == ()
    assert TARGET.render("10.0.0.5") == ("10.0.0.5",)


def test_parameter_set_rejects_duplicates_and_ambiguous_positionals() -> None:
    with pytest.raises(DomainValidationError):
        ensure_parameter_set((FILE, ToolParameter("file", ParameterKind.TEXT)))
    with pytest.raises(DomainValidationError):
        ensure_parameter_set((FILE, ToolParameter("other", ParameterKind.TEXT, flag="--file")))
    with pytest.raises(DomainValidationError):
        ensure_parameter_set((ToolParameter("first", ParameterKind.TEXT), TARGET))
    with pytest.raises(DomainValidationError):
        ensure_parameter_set(ToolParameter(f"p{index}", ParameterKind.TEXT, flag=f"--p{index}") for index in range(33))

    assert ensure_parameter_set((TARGET, ToolParameter("extra", ParameterKind.TEXT))) == (
        TARGET,
        ToolParameter("extra", ParameterKind.TEXT),
    )


def test_tool_validates_its_parameter_set() -> None:
    with pytest.raises(DomainValidationError):
        Tool(name="x", root_path=Path("/opt/tools/x"), parameters=(FILE, FILE))


def test_bind_arguments_in_declaration_order_with_defaults() -> None:
    bound = bind_arguments((FILE, ALGORITHM, VERBOSE, TARGET), {"file": "/evidencias/a.bin", "target": "10.0.0.5"})

    assert bound.errors == ()
    assert bound.arguments == ("--file=/evidencias/a.bin", "--algorithm=sha256", "10.0.0.5")
    assert [(item.parameter.name, item.path) for item in bound.paths] == [("file", Path("/evidencias/a.bin"))]


def test_bind_arguments_reports_every_problem() -> None:
    bound = bind_arguments((FILE, COUNT, TARGET), {"count": "99", "unknown": "x", "target": ""})

    assert bound.arguments == ()
    assert bound.errors == (
        "Parâmetro desconhecido: 'unknown'",
        "Parâmetro obrigatório não informado: Arquivo para analisar",
        "count precisa ser no máximo 10",
        "Parâmetro obrigatório não informado: target",
    )
