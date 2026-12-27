"""Print the OpenAPI schema; CI compares it with frontend/openapi.json.

The schema does not depend on the adapters, so none is plugged in.
"""

import json
import sys
from typing import Any

from running.api.app import Services, create_app


class _Unplugged:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError("export_openapi does not serve requests")


unplugged: Any = _Unplugged()
app = create_app(
    Services(
        athletes=unplugged,
        clock=unplugged,
        current_athlete=unplugged,
        store=unplugged,
        jobs=unplugged,
        source=unplugged,
        decision_facts=unplugged,
        descriptive_facts=unplugged,
    )
)
json.dump(app.openapi(), sys.stdout, indent=2, ensure_ascii=False)
sys.stdout.write("\n")
