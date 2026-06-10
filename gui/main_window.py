from __future__ import annotations

import os
import re
from pathlib import Path

from PySide6.QtCore import Qt, QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QProgressBar,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.checkpoint import TranslationCache
from core.pipeline import TranslationResult, translate_epub
from core.translator import DEFAULT_MODEL, OllamaBackend


TARGET_LANGUAGES = ["Vietnamese", "English", "Japanese", "Korean", "Chinese", "French", "Spanish"]
DEFAULT_MODELS = [os.environ.get("EPUB_AI_TRANSLATOR_MODEL", DEFAULT_MODEL), "llama3.1:8b", "mistral:7b"]


def language_slug(language: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", language.strip()).strip("_").lower()
    return slug or "translated"


def make_output_path(input_path: Path, output_folder: Path, target_language: str) -> Path:
    return output_folder / f"{input_path.stem}_{language_slug(target_language)}.epub"


class TranslationWorker(QObject):
    log = Signal(str)
    progress = Signal(int, int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        input_path: Path,
        output_path: Path,
        target_language: str,
        model: str,
        use_cache: bool,
        resume: bool,
        ollama_url: str,
    ) -> None:
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.target_language = target_language
        self.model = model
        self.use_cache = use_cache
        self.resume = resume
        self.ollama_url = ollama_url
        self._cancel_requested = False

    def request_cancel(self) -> None:
        self._cancel_requested = True
        self.log.emit("Cancel requested. Waiting for the current paragraph to finish...")

    @Slot()
    def run(self) -> None:
        try:
            cache = None
            if self.use_cache:
                cache = TranslationCache(self.output_path.parent / ".epub_ai_translator_cache.json", load_existing=self.resume)

            backend = OllamaBackend(base_url=self.ollama_url)
            result = translate_epub(
                input_path=self.input_path,
                output_path=self.output_path,
                target_language=self.target_language,
                model=self.model,
                backend=backend,
                cache=cache,
                use_cache=self.use_cache,
                retries=2,
                log_callback=self.log.emit,
                progress_callback=self.progress.emit,
                should_cancel=lambda: self._cancel_requested,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        self.finished.emit(result)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EPUB AI Translator")
        self.resize(1080, 640)
        self.thread: QThread | None = None
        self.worker: TranslationWorker | None = None

        self.input_edit = QLineEdit()
        self.output_edit = QLineEdit(str(Path.cwd() / "output"))
        self.ollama_url_edit = QLineEdit(os.environ.get("OLLAMA_HOST", "http://localhost:11434"))

        self.target_combo = QComboBox()
        self.target_combo.addItems(TARGET_LANGUAGES)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(DEFAULT_MODELS)

        self.use_cache_checkbox = QCheckBox("Use cache")
        self.use_cache_checkbox.setChecked(True)
        self.resume_checkbox = QCheckBox("Resume from previous translation")
        self.resume_checkbox.setChecked(True)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m")

        self.log_panel = QPlainTextEdit()
        self.log_panel.setReadOnly(True)
        self.log_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.start_button = QPushButton("Start")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)

        self._build_layout()
        self._connect_signals()

    def _build_layout(self) -> None:
        container = QWidget()
        root = QHBoxLayout(container)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)

        form = QGridLayout()
        form.addWidget(QLabel("Input EPUB"), 0, 0)
        form.addWidget(self.input_edit, 0, 1)
        browse_input = QPushButton("Browse")
        browse_input.clicked.connect(self.browse_input)
        form.addWidget(browse_input, 0, 2)

        form.addWidget(QLabel("Target Language"), 1, 0)
        form.addWidget(self.target_combo, 1, 1, 1, 2)

        form.addWidget(QLabel("Ollama Model"), 2, 0)
        form.addWidget(self.model_combo, 2, 1, 1, 2)

        form.addWidget(QLabel("Ollama URL"), 3, 0)
        form.addWidget(self.ollama_url_edit, 3, 1, 1, 2)

        form.addWidget(QLabel("Output Folder"), 4, 0)
        form.addWidget(self.output_edit, 4, 1)
        browse_output = QPushButton("Browse")
        browse_output.clicked.connect(self.browse_output)
        form.addWidget(browse_output, 4, 2)

        left_layout.addLayout(form)

        options = QHBoxLayout()
        options.addWidget(self.use_cache_checkbox)
        options.addWidget(self.resume_checkbox)
        options.addStretch(1)
        left_layout.addLayout(options)

        actions = QHBoxLayout()
        actions.addWidget(self.start_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch(1)
        left_layout.addLayout(actions)

        left_layout.addWidget(self.progress_bar)
        left_layout.addStretch(1)

        right_layout.addWidget(QLabel("Log"))
        right_layout.addWidget(self.log_panel, stretch=1)

        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([520, 560])
        root.addWidget(splitter)

        self.setCentralWidget(container)

    def _connect_signals(self) -> None:
        self.start_button.clicked.connect(self.start_translation)
        self.cancel_button.clicked.connect(self.cancel_translation)
        self.use_cache_checkbox.toggled.connect(self.resume_checkbox.setEnabled)

    def append_log(self, message: str) -> None:
        self.log_panel.appendPlainText(message)

    @Slot()
    def browse_input(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose EPUB", "", "EPUB files (*.epub)")
        if path:
            self.input_edit.setText(path)
            if not self.output_edit.text().strip():
                self.output_edit.setText(str(Path(path).parent))

    @Slot()
    def browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose Output Folder", self.output_edit.text())
        if path:
            self.output_edit.setText(path)

    def validate_form(self) -> tuple[Path, Path, str, str, str] | None:
        input_path = Path(self.input_edit.text().strip())
        output_folder = Path(self.output_edit.text().strip())
        target_language = self.target_combo.currentText().strip()
        model = self.model_combo.currentText().strip()
        ollama_url = self.ollama_url_edit.text().strip()

        if not input_path.exists() or input_path.suffix.lower() != ".epub":
            QMessageBox.warning(self, "Invalid input", "Choose a valid .epub file.")
            return None
        if not output_folder.exists() or not output_folder.is_dir():
            QMessageBox.warning(self, "Invalid output", "Choose an existing output folder.")
            return None
        if not target_language:
            QMessageBox.warning(self, "Invalid target", "Choose a target language.")
            return None
        if not model:
            QMessageBox.warning(self, "Invalid model", "Choose or enter an Ollama model name.")
            return None
        if not ollama_url:
            QMessageBox.warning(self, "Invalid Ollama URL", "Enter the Ollama URL.")
            return None

        return input_path, make_output_path(input_path, output_folder, target_language), target_language, model, ollama_url

    @Slot()
    def start_translation(self) -> None:
        values = self.validate_form()
        if values is None:
            return

        input_path, output_path, target_language, model, ollama_url = values
        self.log_panel.clear()
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximum(1)
        self.append_log(f"Output: {output_path}")

        self.thread = QThread(self)
        self.worker = TranslationWorker(
            input_path=input_path,
            output_path=output_path,
            target_language=target_language,
            model=model,
            use_cache=self.use_cache_checkbox.isChecked(),
            resume=self.resume_checkbox.isChecked(),
            ollama_url=ollama_url,
        )
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.log.connect(self.append_log)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.translation_finished)
        self.worker.failed.connect(self.translation_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.finished.connect(self.clear_worker)

        self.set_running(True)
        self.thread.start()

    @Slot()
    def cancel_translation(self) -> None:
        if self.worker:
            self.worker.request_cancel()
            self.cancel_button.setEnabled(False)

    @Slot(int, int, str)
    def update_progress(self, done: int, total: int, current: str) -> None:
        self.progress_bar.setMaximum(max(total, 1))
        self.progress_bar.setValue(done)
        self.progress_bar.setFormat(f"{done} / {total}  {current}")

    @Slot(object)
    def translation_finished(self, result: TranslationResult) -> None:
        self.set_running(False)
        if result.cancelled:
            self.append_log("Cancelled. Run again with cache enabled to resume completed segments.")
            return
        self.append_log(
            f"Done. Translated: {result.translated_count}, cache hits: {result.cache_hits}, failed: {result.failed_count}"
        )
        QMessageBox.information(self, "Translation complete", f"Saved:\n{result.output_path}")

    @Slot(str)
    def translation_failed(self, message: str) -> None:
        self.set_running(False)
        self.append_log(f"Error: {message}")
        QMessageBox.critical(self, "Translation failed", message)

    @Slot()
    def clear_worker(self) -> None:
        self.worker = None
        self.thread = None

    def set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)
        self.input_edit.setEnabled(not running)
        self.output_edit.setEnabled(not running)
        self.target_combo.setEnabled(not running)
        self.model_combo.setEnabled(not running)
        self.ollama_url_edit.setEnabled(not running)
        self.use_cache_checkbox.setEnabled(not running)
        self.resume_checkbox.setEnabled(not running and self.use_cache_checkbox.isChecked())
