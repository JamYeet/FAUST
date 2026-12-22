# src/faust_assistant/app.py  -- the entry point: tray icon + FAUST in the background
import sys
import threading

import sounddevice as sd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMenu, QSlider,
                               QSystemTrayIcon, QWidget, QWidgetAction)

import assistant
from config import check_ollama
from settings_window import SettingsWindow
from state import FaustState

STATUS = {   # status: (icon colour, tooltip)
    "loading":   ("#9e9e9e", "FAUST: loading..."),
    "listening": ("#4caf50", "FAUST: listening"),
    "muted":     ("#f0a030", "FAUST: muted (listening, not speaking)"),
    "deafened":  ("#555555", "FAUST: deafened (not listening)"),
    "error":     ("#d9534f", "FAUST: couldn't start - check Settings, then restart FAUST"),
}


def make_icon(colour):
    """A plain coloured circle, drawn in code so no image file is needed."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(colour))
    painter.drawEllipse(8, 8, 48, 48)
    painter.end()
    return QIcon(pixmap)


def current_status(state):
    if state.failed.is_set():
        return "error"
    if not state.ready.is_set():
        return "loading"
    if state.deafened.is_set():
        return "deafened"
    if state.muted.is_set():
        return "muted"
    return "listening"


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)     # a tray app has no window to close
    state = FaustState()

    # --- if Ollama or the model is missing, open setup before starting FAUST ---
    running, has_model = check_ollama()
    if not (running and has_model):
        SettingsWindow().exec()

    # --- FAUST runs on a background thread ---
    def run_assistant():
        try:
            assistant.run(state)
        except BaseException as e:           # includes SystemExit from warm_up()
            print(f"FAUST stopped: {e!r}")
            state.failed.set()

    threading.Thread(target=run_assistant, daemon=True).start()   # daemon: can't keep the app alive

    # --- tray icon and menu ---
    icons = {name: make_icon(colour) for name, (colour, _) in STATUS.items()}
    tray = QSystemTrayIcon(icons["loading"])
    menu = QMenu()

    deafen_action = QAction("Deafen Faust")
    deafen_action.setCheckable(True)
    deafen_action.toggled.connect(lambda on: state.deafened.set() if on else state.deafened.clear())

    mute_action = QAction("Mute Faust")
    mute_action.setCheckable(True)
    mute_action.toggled.connect(lambda on: state.muted.set() if on else state.muted.clear())

    # voice volume slider, shown inside the menu
    volume_widget = QWidget()
    layout = QHBoxLayout(volume_widget)
    layout.setContentsMargins(12, 4, 12, 4)
    layout.addWidget(QLabel("Voice volume"))
    slider = QSlider(Qt.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(int(state.volume * 100))
    slider.valueChanged.connect(lambda value: setattr(state, "volume", value / 100))
    layout.addWidget(slider)
    volume_action = QWidgetAction(menu)
    volume_action.setDefaultWidget(volume_widget)

    def quit_app():
        state.stop.set()
        sd.stop()          # cut off her voice straight away
        tray.hide()
        app.quit()

    settings_action = QAction("Settings...")
    settings_action.triggered.connect(lambda: SettingsWindow().exec())

    quit_action = QAction("Quit")
    quit_action.triggered.connect(quit_app)

    menu.addAction(deafen_action)
    menu.addAction(mute_action)
    menu.addAction(volume_action)
    menu.addSeparator()
    menu.addAction(settings_action)
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.show()

    # --- keep the icon and tooltip in sync (Qt widgets must only be touched on the main thread) ---
    shown = {"status": None}

    def refresh():
        status = current_status(state)
        if status != shown["status"]:
            tray.setIcon(icons[status])
            tray.setToolTip(STATUS[status][1])
            shown["status"] = status

    timer = QTimer()
    timer.timeout.connect(refresh)
    timer.start(300)
    refresh()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()