from __future__ import annotations

import sys

MINIMUM_PYTHON = (3, 11)
UNSUPPORTED_EXIT_CODE = 4


def _run() -> int:
    if sys.version_info < MINIMUM_PYTHON:
        sys.stderr.write("[erro] O instalador do ATROX exige Python 3.11 ou superior.\n")
        return UNSUPPORTED_EXIT_CODE
    from installer.app import main

    return main()


if __name__ == "__main__":
    raise SystemExit(_run())
