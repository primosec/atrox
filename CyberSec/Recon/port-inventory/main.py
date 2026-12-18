from __future__ import annotations

import sys

from port_inventory.cli.app import run

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
