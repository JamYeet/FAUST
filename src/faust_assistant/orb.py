# src/faust_assistant/orb.py
# A small floating orb: white, and it pulses in Faust's eye colour while she speaks.
#   Left-click: stop her if she's replying, otherwise "I'm talking to you" (skips the judge once)
#   Right-click: the same menu as the tray
#   Drag: move it anywhere; the position is remembered
import time

import numpy as np
import sounddevice as sd
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

PULSE_COLOUR = "#BDD7E7"   # Faust's eye colour
ORB_RADIUS = 26            # the white orb itself
WINDOW_SIZE = 130          # leaves room around the orb for the glow
GLOW_EXTRA = 30            # how far the glow reaches at full loudness
LOUDNESS_GAIN = 6.0        # turns speech loudness (RMS) into a 0..1 pulse level
LISTEN_WINDOW_S = 8        # after a click, how long she treats your next line as addressed
DRAG_THRESHOLD = 4         # pixels moved before a press counts as a drag, not a click
FRAME_MS = 33              # about 30 frames per second


def loudness_now(speech, volume):
    """0..1 loudness of her voice right now, from the audio speak() is playing."""
    if speech is None:
        return 0.0
    audio, rate, start = speech
    i = int((time.perf_counter() - start) * rate)
    window = audio[max(0, i - 512): i + 512]
    if len(window) == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(window ** 2))) / max(volume, 0.05)   # undo the volume slider
    return min(1.0, rms * LOUDNESS_GAIN)


class Orb(QWidget):
    def __init__(self, state, menu):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(WINDOW_SIZE, WINDOW_SIZE)
        self.state = state
        self.menu = menu
        self.level = 0.0                 # smoothed pulse level, 0..1
        self.press_global = None         # where a left press started (screen coordinates)
        self.press_window = None         # where the window was when it started
        self.dragged = False

        self.settings = QSettings("FAUST", "FAUST")
        saved = self.settings.value("orb_pos")
        if isinstance(saved, QPoint):
            self.move(saved)
        else:
            screen = QApplication.primaryScreen().availableGeometry()
            self.move(screen.right() - WINDOW_SIZE - 20, screen.bottom() - WINDOW_SIZE - 20)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(FRAME_MS)

    # --- animation ---
    def tick(self):
        target = loudness_now(self.state.speech, self.state.volume)
        rate = 0.5 if target > self.level else 0.15    # rise quickly, fade gently
        self.level += (target - self.level) * rate
        self.setToolTip(self.tooltip())
        self.update()

    def listening_for_you(self):
        return time.time() < self.state.listen_until

    def tooltip(self):
        if self.state.failed.is_set():
            return "FAUST couldn't start. Check Settings, then restart."
        if self.state.deafened.is_set():
            return "Faust is deafened"
        if self.state.speaking.is_set():
            return "Click to stop her"
        return "Click to talk to Faust. Right-click for the menu. Drag to move."

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        centre = QPointF(WINDOW_SIZE / 2, WINDOW_SIZE / 2)

        not_listening = (self.state.deafened.is_set() or self.state.muted.is_set()
                         or not self.state.ready.is_set())

        # glow: grows and brightens with her voice
        if self.level > 0.01:
            reach = ORB_RADIUS + GLOW_EXTRA * self.level
            glow = QRadialGradient(centre, reach)
            colour = QColor(PULSE_COLOUR)
            colour.setAlpha(int(230 * self.level))
            glow.setColorAt(ORB_RADIUS / reach, colour)
            colour.setAlpha(0)
            glow.setColorAt(1.0, colour)
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(centre, reach, reach)
            # a thin, slightly darker ring so the pulse also shows on light backgrounds
            ring = QColor(PULSE_COLOUR).darker(125)
            ring.setAlpha(int(200 * self.level))
            p.setPen(QPen(ring, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centre, ORB_RADIUS + 2 + 6 * self.level, ORB_RADIUS + 2 + 6 * self.level)

        # ring: shown while she's waiting for you after a click
        if self.listening_for_you():
            p.setPen(QPen(QColor(PULSE_COLOUR), 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centre, ORB_RADIUS + 5, ORB_RADIUS + 5)

        # the orb: soft white; grey when she isn't listening; light red if FAUST failed
        if self.state.failed.is_set():
            centre_colour, edge = "#ffffff", "#f3c4c4"
        elif not_listening:
            centre_colour, edge = "#c9cdd0", "#8e959a"
        else:
            centre_colour, edge = "#ffffff", "#dfe6eb"
        body = QRadialGradient(centre - QPointF(8, 8), ORB_RADIUS * 1.4)
        body.setColorAt(0.0, QColor(centre_colour))
        body.setColorAt(1.0, QColor(edge))
        p.setPen(QPen(QColor(0, 0, 0, 40), 1))
        p.setBrush(body)
        p.drawEllipse(centre, ORB_RADIUS, ORB_RADIUS)
        p.end()

    # --- mouse ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_global = event.globalPosition().toPoint()
            self.press_window = self.pos()
            self.dragged = False

    def mouseMoveEvent(self, event):
        if self.press_global is None:
            return
        offset = event.globalPosition().toPoint() - self.press_global
        if offset.manhattanLength() > DRAG_THRESHOLD:
            self.dragged = True
        if self.dragged:
            self.move(self.press_window + offset)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self.press_global is None:
            return
        self.press_global = None
        if self.dragged:
            self.settings.setValue("orb_pos", self.pos())
        else:
            self.on_click()

    def contextMenuEvent(self, event):
        self.menu.exec(event.globalPos())

    def on_click(self):
        if self.state.deafened.is_set() or not self.state.ready.is_set():
            return
        if self.state.speaking.is_set():
            self.state.interrupt.set()      # respond() stops after the current sentence
            sd.stop()                       # and this cuts the current sentence off now
        else:
            self.state.listen_until = time.time() + LISTEN_WINDOW_S
