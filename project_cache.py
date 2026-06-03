"""
Persist project settings, layer order, trait names and weights per folder.
Stored as JSON under the user's app data directory.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from models import Layer, ProjectSettings, Trait

CACHE_VERSION = 1
APP_DIR_NAME = "NFTArtGenerator"
CACHE_FILENAME = "projects_cache.json"


def cache_file_path() -> Path:
    base = Path.home() / ".nft_art_generator"
    base.mkdir(parents=True, exist_ok=True)
    return base / CACHE_FILENAME


def _normalize_folder_key(folder: Path) -> str:
    return str(folder.resolve())


def load_all() -> Dict[str, Any]:
    path = cache_file_path()
    if not path.exists():
        return {"version": CACHE_VERSION, "last_project_folder": "", "projects": {}}
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("invalid cache root")
        data.setdefault("projects", {})
        data.setdefault("last_project_folder", "")
        return data
    except (json.JSONDecodeError, OSError, ValueError):
        return {"version": CACHE_VERSION, "last_project_folder": "", "projects": {}}


def save_all(data: Dict[str, Any]) -> None:
    data["version"] = CACHE_VERSION
    path = cache_file_path()
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_project_entry(folder: Path) -> Optional[Dict[str, Any]]:
    key = _normalize_folder_key(folder)
    return load_all().get("projects", {}).get(key)


def save_project(
    folder: Path,
    settings: ProjectSettings,
    layers: List[Layer],
    layer_order: List[str],
) -> None:
    """Write current UI state for this project folder."""
    data = load_all()
    key = _normalize_folder_key(folder)

    layers_data: Dict[str, Any] = {}
    for layer in layers:
        traits_data: Dict[str, Any] = {}
        for trait in layer.traits:
            traits_data[trait.file_name] = {
                "display_name": trait.display_name,
                "weight": trait.weight,
            }
        layers_data[layer.name] = {"traits": traits_data}

    data["projects"][key] = {
        "base_name": settings.base_name,
        "description": settings.description,
        "total_supply": settings.total_supply,
        "layer_order": layer_order,
        "layers": layers_data,
    }
    data["last_project_folder"] = key
    save_all(data)


def get_last_project_folder() -> Optional[Path]:
    last = load_all().get("last_project_folder", "")
    if not last:
        return None
    path = Path(last)
    return path if path.is_dir() else None


def apply_cache_to_layers(layers: List[Layer], entry: Dict[str, Any]) -> List[str]:
    """
    Merge saved display names, weights, and return saved layer order (top-to-bottom).
    Unknown layers/traits are left at defaults.
    """
    layers_by_name = {layer.name: layer for layer in layers}
    saved_layers: Dict[str, Any] = entry.get("layers", {})

    for layer_name, layer_data in saved_layers.items():
        layer = layers_by_name.get(layer_name)
        if layer is None:
            continue
        traits_saved: Dict[str, Any] = layer_data.get("traits", {})
        by_file = {t.file_name: t for t in layer.traits}
        for file_name, trait_data in traits_saved.items():
            trait = by_file.get(file_name)
            if trait is None:
                continue
            if "display_name" in trait_data:
                trait.display_name = str(trait_data["display_name"])
            if "weight" in trait_data:
                try:
                    trait.weight = max(0, int(trait_data["weight"]))
                except (TypeError, ValueError):
                    pass

    order: List[str] = entry.get("layer_order", [])
    known = {layer.name for layer in layers}
    ordered = [name for name in order if name in known]
    for layer in layers:
        if layer.name not in ordered:
            ordered.append(layer.name)
    return ordered


def resolve_unique_output_dir(target_folder: Path) -> Path:
    """
    Pick output path: output, then output_2, output_3, … if previous exists.
    """
    first = target_folder / "output"
    if not first.exists():
        return first
    n = 2
    while True:
        candidate = target_folder / f"output_{n}"
        if not candidate.exists():
            return candidate
        n += 1
