from __future__ import annotations

from typing import Any

import typer
from typer.core import TyperGroup
from typer.exceptions import TyperException

from atrox.domain.errors import AtroxError
from atrox.presentation.cli.errors import CANCELLED, INTERRUPTED, report, report_error, report_unexpected


class GuardedGroup(TyperGroup):
    def invoke(self, ctx: Any) -> Any:
        try:
            return super().invoke(ctx)
        except (typer.Exit, TyperException):
            raise
        except typer.Abort:
            raise typer.Exit(report(CANCELLED)) from None
        except KeyboardInterrupt:
            raise typer.Exit(report(INTERRUPTED)) from None
        except AtroxError as error:
            raise typer.Exit(report_error(error)) from None
        except Exception as error:
            raise typer.Exit(report_unexpected(error)) from None
