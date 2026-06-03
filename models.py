"""
Data models for layers, traits, and project configuration.
Keeps UI and generation logic decoupled from raw filesystem paths.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


def filename_to_display_name(filename: str) -> str:
    """Convert 'a_skin.png' -> 'A Skin' (stem only, title-cased, underscores to spaces)."""
    stem = Path(filename).stem
    return stem.replace("_", " ").replace("-", " ").title()


@dataclass
class Trait:
    """A single trait image within a layer folder."""

    file_path: Path
    file_name: str
    display_name: str
    weight: int = 1

    @classmethod
    def from_png(cls, path: Path) -> Trait:
        name = path.name
        return cls(
            file_path=path,
            file_name=name,
            display_name=filename_to_display_name(name),
            weight=1,
        )


@dataclass
class Layer:
    """A main trait folder (e.g. Background, Skin) containing multiple traits."""

    name: str
    folder_path: Path
    traits: List[Trait] = field(default_factory=list)

    @property
    def total_weight(self) -> int:
        return max(sum(t.weight for t in self.traits), 1)

    def trait_probability(self, trait: Trait) -> float:
        if not self.traits:
            return 0.0
        return trait.weight / self.total_weight


@dataclass
class ProjectSettings:
    """Global NFT collection settings entered in the left panel."""

    target_folder: Optional[Path] = None
    base_name: str = ""
    description: str = ""
    total_supply: int = 100
    # Resolved per run: output, output_2, output_3, …
    output_dir_name: str = "output"

    def output_root(self) -> Optional[Path]:
        if self.target_folder is None:
            return None
        return self.target_folder / self.output_dir_name

    def images_dir(self) -> Optional[Path]:
        root = self.output_root()
        return root / "images" if root else None

    def metadata_dir(self) -> Optional[Path]:
        root = self.output_root()
        return root / "metadata" if root else None
