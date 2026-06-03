"""
NFT Art Generator — desktop entry point.
PySide6 application with threaded generation and modular UI panels.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QWidget,
)

from generator_engine import GenerationWorker, max_unique_combinations
from models import Layer, ProjectSettings
from project_cache import (
    apply_cache_to_layers,
    get_last_project_folder,
    get_project_entry,
    resolve_unique_output_dir,
    save_project,
)
from ui_components import (
    DARK_STYLESHEET,
    ConfigPanel,
    ExecutionPanel,
    LayersPanel,
    scan_project_folder,
)


class MainWindow(QMainWindow):
    """Main application window wiring configuration, layers, and generation."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NFT Art Generator")
        self.setMinimumSize(1200, 720)
        self.resize(1400, 800)

        self._worker: Optional[GenerationWorker] = None
        self._thread: Optional[QThread] = None
        self._current_folder: Optional[Path] = None
        self._last_output_root: Optional[Path] = None

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        splitter = QSplitter(Qt.Horizontal)

        self.config_panel = ConfigPanel()
        self.config_panel.folder_selected.connect(self._on_folder_selected)
        self.config_panel.settings_changed.connect(self._persist_state)
        splitter.addWidget(self.config_panel)

        self.layers_panel = LayersPanel()
        self.layers_panel.state_changed.connect(self._persist_state)
        splitter.addWidget(self.layers_panel)

        self.execution_panel = ExecutionPanel()
        self.execution_panel.start_clicked.connect(self._on_start_generation)
        self.execution_panel.stop_clicked.connect(self._on_stop_generation)
        splitter.addWidget(self.execution_panel)

        splitter.setSizes([280, 520, 360])
        root.addWidget(splitter)

        self.statusBar().showMessage("Ready — select a trait project folder to begin.")
        self._restore_last_session()

    def _restore_last_session(self) -> None:
        folder = get_last_project_folder()
        if folder is not None:
            self._load_project_folder(folder, from_cache=True)

    def _persist_state(self) -> None:
        if self._current_folder is None:
            return
        layers = self.layers_panel.ordered_layers()
        if not layers:
            return
        settings = self.config_panel.settings()
        settings.target_folder = self._current_folder
        save_project(
            self._current_folder,
            settings,
            layers,
            self.layers_panel.layer_order(),
        )

    def _load_project_folder(self, folder: Path, from_cache: bool = False) -> None:
        layers = scan_project_folder(folder)
        if not layers:
            if not from_cache:
                QMessageBox.warning(
                    self,
                    "No Layers Found",
                    "No subfolders with PNG traits were found.\n\n"
                    "Expected structure:\n"
                    "  YourProject/\n"
                    "    Background/\n"
                    "      blue.png\n"
                    "    Skin/\n"
                    "      green.png",
                )
            self.layers_panel.set_layers([])
            self.statusBar().showMessage("Folder loaded but no valid layers detected.")
            return

        layer_order: Optional[List[str]] = None
        entry = get_project_entry(folder)
        if entry:
            layer_order = apply_cache_to_layers(layers, entry)
            self.config_panel.apply_global_settings(
                base_name=entry.get("base_name", ""),
                description=entry.get("description", ""),
                total_supply=int(entry.get("total_supply", 100)),
            )

        self._current_folder = folder
        self.config_panel.set_target_folder(folder)
        self.layers_panel.set_layers(layers, layer_order=layer_order)

        combos = max_unique_combinations(layers)
        trait_count = sum(len(layer.traits) for layer in layers)
        self.statusBar().showMessage(
            f"Loaded {len(layers)} layer(s), {trait_count} trait(s). "
            f"Max unique combinations: {combos:,}"
        )
        if not from_cache:
            self.execution_panel.append_log(
                f"Project folder: {folder}\n"
                f"Layers: {', '.join(layer.name for layer in layers)}"
            )
        self._persist_state()

    def _on_folder_selected(self, folder: Path) -> None:
        self._load_project_folder(folder, from_cache=False)

    def _validate_before_start(self, settings: ProjectSettings, layers: List[Layer]) -> bool:
        if settings.target_folder is None or not settings.target_folder.is_dir():
            QMessageBox.warning(self, "Validation", "Please select a valid target folder.")
            return False
        if not layers:
            QMessageBox.warning(self, "Validation", "No layers loaded. Select a folder with trait subdirectories.")
            return False
        if settings.total_supply <= 0:
            QMessageBox.warning(self, "Validation", "Total supply must be greater than 0.")
            return False
        if not settings.base_name:
            QMessageBox.warning(self, "Validation", "NFT Base Name is required for metadata export.")
            return False
        if not settings.description:
            QMessageBox.warning(self, "Validation", "Description is required for metadata export.")
            return False
        for layer in layers:
            if not layer.traits:
                QMessageBox.warning(
                    self,
                    "Validation",
                    f"Layer '{layer.name}' has no PNG traits.",
                )
                return False
        max_combos = max_unique_combinations(layers)
        if settings.total_supply > max_combos:
            QMessageBox.warning(
                self,
                "Validation",
                f"Total supply ({settings.total_supply}) exceeds unique combinations ({max_combos}).\n"
                "Reduce supply or add more traits per layer.",
            )
            return False
        return True

    def _on_start_generation(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            QMessageBox.information(self, "Busy", "Generation is already running.")
            return

        settings = self.config_panel.settings()
        if self._current_folder is not None:
            settings.target_folder = self._current_folder
        layers = self.layers_panel.ordered_layers()

        if not self._validate_before_start(settings, layers):
            return

        self._persist_state()

        out_dir = resolve_unique_output_dir(settings.target_folder)  # type: ignore[arg-type]
        settings.output_dir_name = out_dir.name
        self._last_output_root = out_dir

        self.execution_panel.clear_log()
        self.execution_panel.set_progress(0, settings.total_supply)
        self.execution_panel.set_running(True)
        self.execution_panel.append_log(f"--- Generation started → {out_dir.name}/ ---")

        worker = GenerationWorker()
        worker.configure(settings, layers)
        worker.progress.connect(self._on_progress)
        worker.log_message.connect(self.execution_panel.append_log)
        worker.finished_ok.connect(self._on_finished_ok)
        worker.finished_error.connect(self._on_finished_error)
        worker.cancelled.connect(self._on_cancelled)

        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        for signal in (worker.finished_ok, worker.finished_error, worker.cancelled):
            signal.connect(thread.quit)
        thread.finished.connect(self._on_thread_finished)

        self._worker = worker
        self._thread = thread
        thread.start()
        self.statusBar().showMessage(f"Generating… ({out_dir.name})")

    def _on_stop_generation(self) -> None:
        if self._worker is not None:
            self._worker.request_stop()
        self.execution_panel.append_log("Stop requested — finishing current step…")
        self.statusBar().showMessage("Stopping…")

    def _on_progress(self, current: int, total: int) -> None:
        self.execution_panel.set_progress(current, total)

    def _on_finished_ok(self, count: int) -> None:
        out = self._last_output_root or self.config_panel.settings().output_root()
        self.execution_panel.append_log(f"--- Complete: {count} NFT(s) generated ---")
        self.statusBar().showMessage(f"Done — generated {count} NFT(s) in {out.name if out else 'output'}")
        QMessageBox.information(
            self,
            "Success",
            f"Successfully generated {count} NFT(s).\nOutput: {out}",
        )

    def _on_finished_error(self, message: str) -> None:
        self.execution_panel.append_log(f"ERROR: {message}")
        self.statusBar().showMessage("Generation failed.")
        QMessageBox.critical(self, "Generation Error", message)

    def _on_cancelled(self) -> None:
        self.execution_panel.append_log("--- Generation cancelled ---")
        self.statusBar().showMessage("Cancelled.")

    def _on_thread_finished(self) -> None:
        self.execution_panel.set_running(False)
        self._thread = None
        self._worker = None

    def closeEvent(self, event) -> None:
        self._persist_state()
        if self._thread is not None and self._thread.isRunning():
            if self._worker is not None:
                self._worker.request_stop()
            self._thread.wait(3000)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLESHEET)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
