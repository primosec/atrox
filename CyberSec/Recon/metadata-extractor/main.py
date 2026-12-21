from __future__ import annotations

import sys

from metadata_extractor.cli.app import run

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
