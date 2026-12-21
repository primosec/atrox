from __future__ import annotations

import sys

from exposure_report.cli.app import run

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
