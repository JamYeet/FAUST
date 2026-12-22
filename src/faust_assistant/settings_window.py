# src/faust_assistant/settings_window.py
# One window for both first-run setup and the tray's Settings: API keys and the Ollama check.
import threading

import ollama
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QVBoxLayout)

import cloud
import lookup
from config import check_ollama, load_settings, save_settings, test_groq_key
from llm import MODEL

OLLAMA_DOWNLOAD = "https://ollama.com/download"


def progress_value(progress, key):
    """ollama.pull() yields dicts in older versions and objects in newer ones."""
    if isinstance(progress, dict):
        return progress.get(key)
    return getattr(progress, key, None)


class SettingsWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("FAUST settings")
        self.setMinimumWidth(480)
        settings = load_settings()

        intro = QLabel("Faust needs Ollama to run. The API keys are optional: without Groq she runs "
                       "fully local, and without Tavily she can't search the web.")
        intro.setWordWrap(True)

        # --- API keys (hidden as you type) ---
        self.groq_box = QLineEdit(settings["GROQ_API_KEY"])
        self.groq_box.setEchoMode(QLineEdit.Password)
        self.groq_box.setPlaceholderText("Optional: leave blank to run fully local")
        test_button = QPushButton("Test")
        test_button.clicked.connect(self.on_test_groq)
        groq_row = QHBoxLayout()
        groq_row.addWidget(self.groq_box)
        groq_row.addWidget(test_button)
        self.groq_result = QLabel("")

        self.tavily_box = QLineEdit(settings["TAVILY_API_KEY"])
        self.tavily_box.setEchoMode(QLineEdit.Password)
        self.tavily_box.setPlaceholderText("Optional: needed for web search")

        # --- Ollama status ---
        self.ollama_label = QLabel()
        self.ollama_label.setTextFormat(Qt.RichText)
        self.ollama_label.setOpenExternalLinks(True)
        self.ollama_label.setWordWrap(True)
        check_button = QPushButton("Check again")
        check_button.clicked.connect(self.refresh_ollama_status)
        self.pull_button = QPushButton(f"Download {MODEL}")
        self.pull_button.clicked.connect(self.on_pull_model)
        ollama_buttons = QHBoxLayout()
        ollama_buttons.addWidget(check_button)
        ollama_buttons.addWidget(self.pull_button)
        ollama_buttons.addStretch()

        form = QFormLayout()
        form.addRow("Groq API key", groq_row)
        form.addRow("", self.groq_result)
        form.addRow("Tavily API key", self.tavily_box)
        form.addRow("Ollama", self.ollama_label)
        form.addRow("", ollama_buttons)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.on_save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(buttons)

        # the model download runs on a thread; this timer shows its progress on the main thread
        self.pull_status = None
        self.pull_timer = QTimer(self)
        self.pull_timer.timeout.connect(self.show_pull_status)

        self.refresh_ollama_status()

    # --- Ollama ---
    def refresh_ollama_status(self):
        running, has_model = check_ollama()
        if not running:
            text = f"✗ Not running. <a href='{OLLAMA_DOWNLOAD}'>Get Ollama</a>, start it, then press Check again."
        elif not has_model:
            text = f"✗ Running, but {MODEL} isn't downloaded yet."
        else:
            text = f"✓ Running, {MODEL} ready"
        self.ollama_label.setText(text)
        self.pull_button.setVisible(running and not has_model)

    def on_pull_model(self):
        self.pull_button.setEnabled(False)
        self.pull_status = "Starting download..."
        self.pull_timer.start(500)
        threading.Thread(target=self.pull_model, daemon=True).start()

    def pull_model(self):
        """Background thread: only sets pull_status, never touches widgets."""
        try:
            for progress in ollama.pull(MODEL, stream=True):
                total = progress_value(progress, "total")
                done = progress_value(progress, "completed")
                if total and done:
                    self.pull_status = f"Downloading {MODEL}... {done * 100 // total}%"
                else:
                    self.pull_status = progress_value(progress, "status") or "Downloading..."
            self.pull_status = "done"
        except Exception as e:
            self.pull_status = f"error: {e}"

    def show_pull_status(self):
        status = self.pull_status
        if status == "done":
            self.pull_timer.stop()
            self.pull_button.setEnabled(True)
            self.refresh_ollama_status()
        elif status and status.startswith("error"):
            self.pull_timer.stop()
            self.pull_button.setEnabled(True)
            self.ollama_label.setText(f"✗ Download failed: {status[7:]}")
        elif status:
            self.ollama_label.setText(status)

    # --- keys ---
    def on_test_groq(self):
        self.groq_result.setText("Testing...")
        QApplication.processEvents()          # show "Testing..." before the call blocks
        if test_groq_key(self.groq_box.text().strip()):
            self.groq_result.setText("✓ Key works")
        else:
            self.groq_result.setText("✗ Groq didn't accept this key (or there's no internet)")

    def on_save(self):
        settings = {
            "GROQ_API_KEY": self.groq_box.text().strip(),
            "TAVILY_API_KEY": self.tavily_box.text().strip(),
        }
        save_settings(settings)
        cloud.set_api_key(settings["GROQ_API_KEY"])      # takes effect from her next reply
        lookup.set_api_key(settings["TAVILY_API_KEY"])
        self.accept()
