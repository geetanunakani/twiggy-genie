import json
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.services.ingestion.normalizer import clean


@dataclass
class Result:
    valid: list = field(default_factory=list)
    invalid: list = field(default_factory=list)  # {"id", "reason"}
    skipped: list = field(default_factory=list)  # repeated identical records


def validate(rows: list, model, known_restaurants: set | None = None) -> Result:
    result, groups = Result(), {}
    for position, raw in enumerate(rows):
        row = clean(raw)
        key = row.get("id") if isinstance(row, dict) else None
        key = key if isinstance(key, str) else f"row {position}"
        groups.setdefault(key, []).append(row)

    for key, group in groups.items():
        if len({json.dumps(row, sort_keys=True) for row in group}) > 1:
            # Two versions of one id: we cannot know which is right.
            result.invalid += [{"id": key, "reason": "conflicting duplicate id"}] * len(group)
            continue
        result.skipped += [{"id": key, "reason": "exact duplicate"}] * (len(group) - 1)
        try:
            record = model.model_validate(group[0])
        except ValidationError as exc:
            reason = "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'record'}: {e['msg']}" for e in exc.errors()
            )
            result.invalid.append({"id": key, "reason": reason})
            continue
        if known_restaurants is not None and record.restaurant_id not in known_restaurants:
            result.invalid.append({"id": key, "reason": "unknown or invalid restaurant_id"})
            continue
        result.valid.append(record)
    return result
