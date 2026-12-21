from __future__ import annotations

import sys

from network_mapper.cli.app import run

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
