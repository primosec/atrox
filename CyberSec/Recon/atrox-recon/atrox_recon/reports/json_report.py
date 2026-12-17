from __future__ import annotations

import json

from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.serialization import result_document


def render_json(result: ReconResult) -> str:
    return json.dumps(result_document(result), ensure_ascii=False, indent=2) + "\n"
