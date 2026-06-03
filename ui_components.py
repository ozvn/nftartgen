"""
Reusable UI widgets and panel layouts for the NFT Art Generator.
Dark theme, drag-and-drop layer list, and trait detail table.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models import Layer, ProjectSettings, Trait

# ---------------------------------------------------------------------------
# Global dark theme stylesheet
# ---------------------------------------------------------------------------

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1a1b26;
    color: #c0caf5;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #3b4261;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 14px;
    font-weight: bold;
    color: #7aa2f7;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}
QLineEdit, QSpinBox, QPlainTextEdit, QListWidget, QTableWidget {
    background-color: #24283b;
    border: 1px solid #3b4261;
    border-radius: 4px;
    padding: 6px;
    color: #c0caf5;
    selection-background-color: #565f89;
}
QListWidget::item {
    padding: 8px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background-color: #414868;
}
QListWidget::item:hover {
    background-color: #32344a;
}
QPushButton {
    background-color: #7aa2f7;
    color: #1a1b26;
    border: none;
    border-radius: 6px;
    padding: 10px 18px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #89b4fa;
}
QPushButton:pressed {
    background-color: #5a7fd4;
}
QPushButton:disabled {
    background-color: #3b4261;
    color: #565f89;
}
QPushButton#startButton {
    background-color: #9ece6a;
    font-size: 15px;
    padding: 14px 24px;
}
QPushButton#startButton:hover {
    background-color: #b9f27c;
}
QPushButton#dangerButton {
    background-color: #f7768e;
}
QProgressBar {
    border: 1px solid #3b4261;
    border-radius: 4px;
    text-align: center;
    background-color: #24283b;
    color: #c0caf5;
}
QProgressBar::chunk {
    background-color: #9ece6a;
    border-radius: 3px;
}
QHeaderView::section {
    background-color: #32344a;
    color: #7aa2f7;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #3b4261;
}
QTableWidget {
    gridline-color: #3b4261;
}
QSplitter::handle {
    background-color: #3b4261;
    width: 2px;
}
QLabel#hintLabel {
    color: #565f89;
    font-size: 11px;
}
"""


class DragDropLayerList(QListWidget):
    """
    Layer ordering list with internal drag-and-drop reordering.
    Top of list = highest visual layer; bottom = background (lowest).
    """

    order_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)

    def dropEvent(self, event) -> None:
        super().dropEvent(event)
        self.order_changed.emit()

    def layer_names_top_to_bottom(self) -> List[str]:
        """Return layer names from top (highest z) to bottom (background)."""
        return [self.item(i).text() for i in range(self.count())]

    def layer_names_bottom_to_top(self) -> List[str]:
        return list(reversed(self.layer_names_top_to_bottom()))


class TraitTable(QTableWidget):
    """
    Trait detail grid: display name, weight, and live probability %.
    """

    weights_changed = Signal()

    COL_DISPLAY = 0
    COL_WEIGHT = 1
    COL_PROB = 2

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setColumnCount(3)
        self.setHorizontalHeaderLabels(["Display Name", "Weight", "Probability"])
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setAlternatingRowColors(True)
        self._current_layer: Optional[Layer] = None
        self.cellChanged.connect(self._on_cell_changed)

    def load_layer(self, layer: Optional[Layer]) -> None:
        self.blockSignals(True)
        self.setRowCount(0)
        self._current_layer = layer
        if layer is None:
            self.blockSignals(False)
            return

        for row, trait in enumerate(layer.traits):
            self.insertRow(row)
            name_item = QTableWidgetItem(trait.display_name)
            name_item.setFlags(name_item.flags() | Qt.ItemIsEditable)
            self.setItem(row, self.COL_DISPLAY, name_item)

            weight_item = QTableWidgetItem(str(trait.weight))
            weight_item.setTextAlignment(Qt.AlignCenter)
            weight_item.setFlags(weight_item.flags() | Qt.ItemIsEditable)
            self.setItem(row, self.COL_WEIGHT, weight_item)

            prob_item = QTableWidgetItem("")
            prob_item.setFlags(prob_item.flags() & ~Qt.ItemIsEditable)
            prob_item.setTextAlignment(Qt.AlignCenter)
            self.setItem(row, self.COL_PROB, prob_item)

        self._refresh_probabilities()
        self.blockSignals(False)

    def _on_cell_changed(self, row: int, column: int) -> None:
        layer = self._current_layer
        if layer is None or row >= len(layer.traits):
            return

        trait = layer.traits[row]
        if column == self.COL_DISPLAY:
            text = self.item(row, self.COL_DISPLAY)
            if text:
                trait.display_name = text.text().strip() or trait.display_name
        elif column == self.COL_WEIGHT:
            text = self.item(row, self.COL_WEIGHT)
            if text:
                try:
                    trait.weight = max(0, int(text.text().strip()))
                except ValueError:
                    trait.weight = 1
                    text.setText("1")
        self._refresh_probabilities()
        if column in (self.COL_DISPLAY, self.COL_WEIGHT):
            self.weights_changed.emit()

    def _refresh_probabilities(self) -> None:
        layer = self._current_layer
        if layer is None:
            return
        total = layer.total_weight
        for row, trait in enumerate(layer.traits):
            prob = trait.weight / total if total else 0.0
            item = self.item(row, self.COL_PROB)
            if item:
                item.setText(f"{prob * 100:.2f}%")


class ConfigPanel(QGroupBox):
    """Left panel: folder picker and global project settings."""

    folder_selected = Signal(Path)
    settings_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("Configuration", parent)
        layout = QVBoxLayout(self)

        self.folder_label = QLabel("No folder selected")
        self.folder_label.setWordWrap(True)
        self.folder_label.setObjectName("hintLabel")
        layout.addWidget(self.folder_label)

        browse_btn = QPushButton("Select Target Folder")
        browse_btn.clicked.connect(self._browse_folder)
        layout.addWidget(browse_btn)

        form = QFormLayout()
        self.base_name = QLineEdit()
        self.base_name.setPlaceholderText("CryptoPunk")
        form.addRow("NFT Base Name:", self.base_name)

        self.description = QLineEdit()
        self.description.setPlaceholderText("Collection description")
        form.addRow("Description:", self.description)

        self.total_supply = QSpinBox()
        self.total_supply.setRange(1, 1_000_000)
        self.total_supply.setValue(100)
        form.addRow("Total Supply:", self.total_supply)

        layout.addLayout(form)
        layout.addStretch()

        self.base_name.textChanged.connect(self.settings_changed.emit)
        self.description.textChanged.connect(self.settings_changed.emit)
        self.total_supply.valueChanged.connect(self.settings_changed.emit)

    def set_target_folder(self, folder: Path) -> None:
        self.folder_label.setText(str(folder))

    def apply_global_settings(
        self,
        base_name: str = "",
        description: str = "",
        total_supply: int = 100,
    ) -> None:
        self.base_name.setText(base_name)
        self.description.setText(description)
        self.total_supply.setValue(total_supply)

    def _browse_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select Trait Project Folder")
        if path:
            folder = Path(path)
            self.folder_label.setText(str(folder))
            self.folder_selected.emit(folder)

    def settings(self) -> ProjectSettings:
        folder_text = self.folder_label.text()
        target = Path(folder_text) if folder_text != "No folder selected" else None
        return ProjectSettings(
            target_folder=target,
            base_name=self.base_name.text().strip(),
            description=self.description.text().strip(),
            total_supply=self.total_supply.value(),
        )


class LayersPanel(QGroupBox):
    """Middle panel: layer list + trait table."""

    layer_selected = Signal(object)  # Layer or None
    state_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("Layers & Traits", parent)
        layout = QVBoxLayout(self)

        hint = QLabel("Top = highest layer · Bottom = background (drag to reorder)")
        hint.setObjectName("hintLabel")
        layout.addWidget(hint)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("Main Layers"))
        self.layer_list = DragDropLayerList()
        self.layer_list.currentRowChanged.connect(self._on_layer_row_changed)
        self.layer_list.order_changed.connect(self._on_order_changed)
        left_layout.addWidget(self.layer_list)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(QLabel("Traits (selected layer)"))
        self.trait_table = TraitTable()
        self.trait_table.weights_changed.connect(self.state_changed.emit)
        right_layout.addWidget(self.trait_table)
        splitter.addWidget(right)

        splitter.setSizes([220, 480])
        layout.addWidget(splitter)

        self._layers: dict[str, Layer] = {}
        self._ordered_names: List[str] = []

    def set_layers(
        self,
        layers: List[Layer],
        layer_order: Optional[List[str]] = None,
    ) -> None:
        self._layers = {layer.name: layer for layer in layers}
        if layer_order:
            names = [n for n in layer_order if n in self._layers]
            for layer in layers:
                if layer.name not in names:
                    names.append(layer.name)
            self._ordered_names = names
        else:
            self._ordered_names = [layer.name for layer in layers]

        self.layer_list.clear()
        for name in self._ordered_names:
            layer = self._layers.get(name)
            if layer is None:
                continue
            item = QListWidgetItem(layer.name)
            item.setToolTip(str(layer.folder_path))
            self.layer_list.addItem(item)
        if layers:
            self.layer_list.setCurrentRow(0)
            self._emit_current_layer()
        else:
            self.trait_table.load_layer(None)
            self.layer_selected.emit(None)

    def layer_order(self) -> List[str]:
        return self.layer_list.layer_names_top_to_bottom()

    def ordered_layers(self) -> List[Layer]:
        """Layers top-to-bottom as shown in the list (highest z first)."""
        names = self.layer_list.layer_names_top_to_bottom()
        return [self._layers[n] for n in names if n in self._layers]

    def _sync_order_from_list(self) -> None:
        self._ordered_names = self.layer_list.layer_names_top_to_bottom()

    def _on_order_changed(self) -> None:
        self._sync_order_from_list()
        self.state_changed.emit()

    def _on_layer_row_changed(self, row: int) -> None:
        if row < 0:
            self.trait_table.load_layer(None)
            self.layer_selected.emit(None)
            return
        self._emit_current_layer()

    def _emit_current_layer(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        item = self.layer_list.item(row)
        if item is None:
            return
        name = item.text()
        layer = self._layers.get(name)
        self.trait_table.load_layer(layer)
        self.layer_selected.emit(layer)


class ExecutionPanel(QGroupBox):
    """Right panel: start/stop, progress, and log console."""

    start_clicked = Signal()
    stop_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("Generation", parent)
        layout = QVBoxLayout(self)

        self.start_btn = QPushButton("START GENERATION")
        self.start_btn.setObjectName("startButton")
        self.start_btn.clicked.connect(self.start_clicked.emit)
        layout.addWidget(self.start_btn)

        btn_row = QHBoxLayout()
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_clicked.emit)
        btn_row.addWidget(self.stop_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("%v / %m")
        layout.addWidget(self.progress)

        layout.addWidget(QLabel("Log"))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        font = QFont("Consolas", 10)
        font.setStyleHint(QFont.Monospace)
        self.log.setFont(font)
        layout.addWidget(self.log)

    def append_log(self, message: str) -> None:
        self.log.appendPlainText(message)

    def clear_log(self) -> None:
        self.log.clear()

    def set_running(self, running: bool) -> None:
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)

    def set_progress(self, current: int, total: int) -> None:
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(current)


def scan_project_folder(folder: Path) -> List[Layer]:
    """
    Scan immediate subdirectories as layers; load .png files as traits.
    Initial list order: alphabetical folder names (user can reorder).
    """
    if not folder.is_dir():
        return []

    layers: List[Layer] = []
    for subdir in sorted(folder.iterdir()):
        if not subdir.is_dir():
            continue
        name_lower = subdir.name.lower()
        if name_lower == "output" or name_lower.startswith("output_"):
            continue
        pngs = sorted({p.resolve() for p in subdir.iterdir() if p.suffix.lower() == ".png"})
        if not pngs:
            continue
        traits = [Trait.from_png(Path(p)) for p in pngs]
        layers.append(Layer(name=subdir.name, folder_path=subdir, traits=traits))
    return layers
