from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from atrox.domain.entities import ToolParameter
from atrox.domain.errors import DomainValidationError


@dataclass(frozen=True, slots=True)
class PathArgument:
    parameter: ToolParameter
    path: Path


@dataclass(frozen=True, slots=True)
class BoundArguments:
    arguments: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    paths: tuple[PathArgument, ...] = ()


def bind_arguments(parameters: Sequence[ToolParameter], values: Mapping[str, str]) -> BoundArguments:
    known = {parameter.name for parameter in parameters}
    errors = [f"Parâmetro desconhecido: {name!r}" for name in sorted(set(values) - known)]
    arguments: list[str] = []
    paths: list[PathArgument] = []
    for parameter in parameters:
        raw = values.get(parameter.name) or parameter.default
        if raw is None:
            if parameter.required:
                errors.append(f"Parâmetro obrigatório não informado: {parameter.display_label}")
            continue
        try:
            value = parameter.normalize(raw)
        except DomainValidationError as error:
            errors.append(str(error))
            continue
        arguments.extend(parameter.render(value))
        if parameter.kind.is_path:
            paths.append(PathArgument(parameter, Path(value)))
    return BoundArguments(tuple(arguments), tuple(errors), tuple(paths))
