from __future__ import annotations

import math

STANDARD_BUTTONS = {0: "south", 1: "east", 2: "west", 3: "north", 4: "left_shoulder", 5: "right_shoulder", 8: "start", 9: "select"}


def map_button(code: int) -> str | None:
    return STANDARD_BUTTONS.get(code)


def map_axis(axis: str, value: float, deadzone: float = 0.15) -> float:
    return 0.0 if abs(value) < deadzone else max(-1.0, min(1.0, value))


def normalize_action_table(bindings: list[dict]) -> list[dict]:
    """Validate and normalize a controller action/remap table.

    Rejects missing/blank labels or duplicate action identifiers so UI overlays
    never render empty button prompts.
    """
    if not bindings:
        raise ValueError("action table must not be empty")
    normalized: list[dict] = []
    seen_ids: set[str] = set()
    for entry in bindings:
        action_id = str(entry.get("action_id", "")).strip()
        label = str(entry.get("label", "")).strip()
        code = entry.get("code")
        if not action_id:
            raise ValueError("action_id must not be blank")
        if not label:
            raise ValueError(f"label must not be blank for action '{action_id}'")
        if not isinstance(code, int) or isinstance(code, bool) or code < 0:
            raise ValueError(f"invalid button code for action '{action_id}'")
        folded = action_id.casefold()
        if folded in seen_ids:
            raise ValueError(f"duplicate action_id '{action_id}'")
        seen_ids.add(folded)
        normalized.append({"action_id": action_id, "label": label, "code": code})
    return normalized


def supersampled_glyph_metrics(
    base_size_px: int,
    *,
    scale: int = 4,
    max_raster_px: int = 2048,
) -> dict:
    """Compute crisp supersampled vector glyph rasterization and downscale metrics."""
    if not isinstance(base_size_px, int) or isinstance(base_size_px, bool) or base_size_px <= 0:
        raise ValueError("base_size_px must be a positive integer")
    if not isinstance(scale, int) or isinstance(scale, bool) or scale not in {1, 2, 4, 8}:
        raise ValueError("scale must be one of 1, 2, 4, or 8")
    raster_px = base_size_px * scale
    if raster_px > max_raster_px:
        raise ValueError("supersampled glyph exceeds max_raster_px")
    return {
        "base_size_px": base_size_px,
        "scale": scale,
        "raster_px": raster_px,
        "inv_scale": 1.0 / float(scale),
        "mip_levels": int(math.log2(scale)) + 1,
    }
