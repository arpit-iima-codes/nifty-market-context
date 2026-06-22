"""Write the MarketContext JSON Schema to market_context.schema.json in the repo root."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schema import MarketContext

output = Path(__file__).resolve().parents[1] / "market_context.schema.json"
schema = MarketContext.model_json_schema()
output.write_text(json.dumps(schema, indent=2), encoding="utf-8")
print(f"Written: {output}")
