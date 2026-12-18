#!/usr/bin/env python3
"""Validate the shared scene manifest and sliced map data."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets/scene-manifest.json"
CAFE_MAP = ROOT / "godot-client/assets/cafe-map.json"


def expand_segments(segments: list[list[int]]) -> set[tuple[int, int]]:
    cells: set[tuple[int, int]] = set()
    for segment in segments:
        x1, y1, x2, y2 = segment
        cells.update((x, y) for y in range(min(y1, y2), max(y1, y2) + 1) for x in range(min(x1, x2), max(x1, x2) + 1))
    return cells


def validate() -> dict[str, object]:
    manifest = json.loads(MANIFEST.read_text())
    scenes = manifest["scenes"]
    assert len(scenes) == 12, len(scenes)
    assert len({scene["scene_id"] for scene in scenes}) == 12
    scene_by_id = {scene["scene_id"]: scene for scene in scenes}
    for scene in scenes:
        spots = scene["spots"]
        ids = {spot["id"] for spot in spots}
        assert len(ids) == len(spots), scene["scene_id"]
        for spot in spots:
            assert 0 <= spot["x"] <= 1 and 0 <= spot["y"] <= 1, spot["id"]
            assert set(spot["reroute"]).issubset(ids - {spot["id"]}), spot["id"]

    sliced = {"cafe": CAFE_MAP}
    report: dict[str, object] = {"scenes": len(scene_by_id), "sliced": {}}
    for scene_id, map_path in sliced.items():
        data = json.loads(map_path.read_text())
        width, height = data["width"], data["height"]
        assert data["version"] == 1 and data["tile_size"] > 0
        assert data["navigation"] == "astar_grid_4_connected"
        layers = data["layers"]
        collision = expand_segments(layers["collision"])
        for cell in collision:
            assert 0 <= cell[0] < width and 0 <= cell[1] < height, cell
        assert set(data["spots"]) == {spot["id"] for spot in scene_by_id[scene_id]["spots"]}
        for spot_id, cell in data["spots"].items():
            assert 0 <= cell[0] < width and 0 <= cell[1] < height, spot_id
            assert tuple(cell) not in collision, spot_id
        report["sliced"][scene_id] = {"width": width, "height": height, "collision_cells": len(collision), "spots": len(data["spots"])}
    return report


if __name__ == "__main__":
    result = validate()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
