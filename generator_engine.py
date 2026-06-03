"""
NFT generation engine: weighted trait selection, DNA uniqueness,
Pillow compositing, and CSV metadata export. Runs on a QThread worker.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from PIL import Image
from PySide6.QtCore import QObject, Signal

from models import Layer, ProjectSettings, Trait


def max_unique_combinations(layers: List[Layer]) -> int:
    """Product of trait counts per layer — upper bound on unique DNAs."""
    if not layers:
        return 0
    total = 1
    for layer in layers:
        if not layer.traits:
            return 0
        total *= len(layer.traits)
    return total


def weighted_choice(traits: List[Trait]) -> Trait:
    """Pick one trait using integer weights."""
    weights = [max(t.weight, 0) for t in traits]
    total = sum(weights)
    if total <= 0:
        return random.choice(traits)
    return random.choices(traits, weights=weights, k=1)[0]


def build_dna(layer_traits: List[Tuple[str, str]]) -> str:
    """
    Build DNA string from (layer_name, display_name) pairs.
    Example: Background:Blue-Skin:Green-Head:Cap
    """
    return "-".join(f"{layer}:{trait}" for layer, trait in layer_traits)


class GenerationWorker(QObject):
    """
    Worker object moved to a QThread. Emits progress and log lines
    back to the main window via Qt signals.
    """

    progress = Signal(int, int)  # current, total
    log_message = Signal(str)
    finished_ok = Signal(int)
    finished_error = Signal(str)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._layers: List[Layer] = []
        self._settings = ProjectSettings()
        self._stop_requested = False

    def configure(self, settings: ProjectSettings, layers: List[Layer]) -> None:
        self._settings = settings
        self._layers = layers
        self._stop_requested = False

    def request_stop(self) -> None:
        self._stop_requested = True

    def run(self) -> None:
        try:
            count = self._generate()
            if count >= 0:
                self.finished_ok.emit(count)
        except Exception as exc:
            self.finished_error.emit(str(exc))

    def _generate(self) -> int:
        settings = self._settings
        layers = self._layers
        supply = settings.total_supply

        if not layers:
            self.finished_error.emit("No layers loaded.")
            return -1

        for layer in layers:
            if not layer.traits:
                self.finished_error.emit(f"Layer '{layer.name}' has no PNG traits.")
                return -1

        max_combos = max_unique_combinations(layers)
        if supply > max_combos:
            self.finished_error.emit(
                f"Requested supply ({supply}) exceeds unique combinations ({max_combos}). "
                "Reduce total supply or add more traits."
            )
            return -1

        images_dir = settings.images_dir()
        metadata_dir = settings.metadata_dir()
        assert images_dir and metadata_dir

        images_dir.mkdir(parents=True, exist_ok=True)
        metadata_dir.mkdir(parents=True, exist_ok=True)

        dna_cache: Set[str] = set()
        metadata_rows: List[Dict[str, str]] = []
        layer_names = [layer.name for layer in layers]

        # Compositing order: bottom layer first (last in list), top layer last (first in list).
        composite_order = list(reversed(layers))

        max_attempts_per_token = max(supply * 50, 1000)
        generated = 0
        token_id = 1

        out_root = settings.output_root()
        self.log_message.emit(
            f"Output folder: {out_root}\n"
            f"Starting generation: {supply} NFT(s), max unique combos: {max_combos}"
        )

        while generated < supply:
            if self._stop_requested:
                self.cancelled.emit()
                return -1

            attempts = 0
            selected: Optional[List[Tuple[Layer, Trait]]] = None
            dna = ""

            while attempts < max_attempts_per_token:
                attempts += 1
                picks: List[Tuple[Layer, Trait]] = []
                dna_parts: List[Tuple[str, str]] = []
                for layer in layers:
                    trait = weighted_choice(layer.traits)
                    picks.append((layer, trait))
                    dna_parts.append((layer.name, trait.display_name))
                dna = build_dna(dna_parts)
                if dna not in dna_cache:
                    dna_cache.add(dna)
                    selected = picks
                    break
                self.log_message.emit(f"Duplicate DNA skipped (reshuffle): {dna}")

            if selected is None:
                self.finished_error.emit(
                    f"Could not find unique DNA for token #{token_id} after {max_attempts_per_token} tries. "
                    f"Generated {generated} of {supply}."
                )
                return -1

            image = self._composite(selected, composite_order)
            out_name = f"{token_id}.png"
            out_path = images_dir / out_name
            image.save(out_path, "PNG")

            row = self._metadata_row(token_id, selected, out_name, layer_names)
            metadata_rows.append(row)

            generated += 1
            token_id += 1
            self.progress.emit(generated, supply)
            self.log_message.emit(f"Created #{generated}: {out_name} | DNA: {dna}")

        csv_path = metadata_dir / "metadata.csv"
        self._write_csv(csv_path, metadata_rows, layer_names)
        self.log_message.emit(f"Metadata saved: {csv_path}")
        self.log_message.emit(f"Images saved: {images_dir}")
        return generated

    def _composite(
        self,
        selected: List[Tuple[Layer, Trait]],
        composite_order: List[Layer],
    ) -> Image.Image:
        """Stack layers bottom-to-top using alpha compositing."""
        trait_by_layer = {layer.name: trait for layer, trait in selected}
        base: Optional[Image.Image] = None

        for layer in composite_order:
            trait = trait_by_layer.get(layer.name)
            if trait is None:
                continue
            layer_img = Image.open(trait.file_path).convert("RGBA")
            if base is None:
                base = layer_img
            else:
                if layer_img.size != base.size:
                    layer_img = layer_img.resize(base.size, Image.Resampling.LANCZOS)
                base = Image.alpha_composite(base, layer_img)

        if base is None:
            raise RuntimeError("Composite produced no image.")
        return base

    def _metadata_row(
        self,
        token_id: int,
        selected: List[Tuple[Layer, Trait]],
        file_name: str,
        layer_names: List[str],
    ) -> Dict[str, str]:
        settings = self._settings
        name = f"{settings.base_name} #{token_id}"

        row: Dict[str, str] = {
            "tokenID": str(token_id),
            "name": name,
            "description": settings.description,
            "file_name": file_name,
        }
        trait_map = {layer.name: trait.display_name for layer, trait in selected}
        for ln in layer_names:
            row[f"attributes[{ln}]"] = trait_map.get(ln, "")
        return row

    def _write_csv(
        self,
        path: Path,
        rows: List[Dict[str, str]],
        layer_names: List[str],
    ) -> None:
        fieldnames = [
            "tokenID",
            "name",
            "description",
            "file_name",
        ] + [f"attributes[{ln}]" for ln in layer_names]

        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

