"""
amadeus_orchestrator - Realtime ASR UI (PySide6)

Pipeline:
  MicrophoneStream -> PCM_S16LE chunks -> MiracleASRServer (TCP streaming)
                                       -> PARTIAL / FINAL text -> UI

Rules:
- This process does NO local inference.
- All ASR work is delegated to MiracleASRServer over TCP.
- Audio is captured locally and streamed in real-time.
"""

from __future__ import annotations

import os
import sys
import time
import threading
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd
from dotenv import load_dotenv

from PySide6.QtCore import Qt, Signal, Slot, QObject, QTimer
from PySide6.QtGui import QColor, QPainter, QFont, QPen, QBrush, QLinearGradient
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from amadeus_orchestrator.client.streaming_client import (
    NfcpStreamClient,
    STREAM_EVENT_FINAL,
    STREAM_EVENT_PARTIAL,
)
from amadeus_orchestrator.input.microphone import (
    MicrophoneStream,
    float32_to_pcm_s16le,
    list_input_devices,
)

# ---------------------------------------------------------------------------
# Defaults from environment
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)

_DEFAULT_HOST = os.getenv("AMADEUS_ASR_HOST", "127.0.0.1")
_DEFAULT_PORT = int(os.getenv("AMADEUS_ASR_PORT", "8070"))
_DEFAULT_SAMPLERATE = int(os.getenv("AMADEUS_MIC_SAMPLERATE", "16000"))
_DEFAULT_CHANNELS = int(os.getenv("AMADEUS_MIC_CHANNELS", "1"))
_CHUNK_INTERVAL_SEC = 0.3  # PCM chunk 전송 간격


# ═══════════════════════════════════════════════════════════════════════════
# Level Gauge Widget  (NeuroFlow LevelGaugeWidget 패턴)
# ═══════════════════════════════════════════════════════════════════════════

class LevelGaugeWidget(QWidget):
    """실시간 음량 레벨 바."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMinimumHeight(28)
        self.setMaximumHeight(32)
        self.setMinimumWidth(200)
        self._level: float = 0.0
        self._peak: float = 0.0
        self._peak_ts: float = 0.0

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, level))
        now = time.time()
        if self._level >= self._peak:
            self._peak = self._level
            self._peak_ts = now
        elif now - self._peak_ts > 1.5:
            self._peak = max(self._level, self._peak * 0.92)
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, m = self.width(), self.height(), 2
        bw, bh = w - m * 2, h - m * 2

        p.fillRect(m, m, bw, bh, QColor(30, 30, 30))

        lw = int(bw * self._level)
        if lw > 0:
            grad = QLinearGradient(m, 0, m + bw, 0)
            grad.setColorAt(0.0, QColor(0, 200, 0))
            grad.setColorAt(0.6, QColor(200, 200, 0))
            grad.setColorAt(1.0, QColor(220, 0, 0))
            p.fillRect(m, m, lw, bh, QBrush(grad))

        px = m + int(bw * self._peak)
        if px > m + 2:
            p.setPen(QPen(QColor(255, 255, 255), 2))
            p.drawLine(px, m, px, m + bh)

        db = max(-60.0, 20.0 * np.log10(self._level + 1e-10)) if self._level > 0 else -60.0
        p.setPen(QColor(220, 220, 220))
        p.setFont(QFont("Consolas", 9))
        p.drawText(m + 4, m, bw - 8, bh,
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   f"{db:.1f} dB")
        p.end()


# ═══════════════════════════════════════════════════════════════════════════
# Streaming Bridge  (background thread → Qt signals)
# ═══════════════════════════════════════════════════════════════════════════

class StreamingBridge(QObject):
    """마이크 캡처 + TCP 스트리밍을 백그라운드 스레드에서 수행, Qt 시그널로 결과 전달."""

    partial_text = Signal(str, int)       # text, sequence_no
    final_text = Signal(str, int)         # text, sequence_no
    status_changed = Signal(str, str)     # message, css_color
    error_occurred = Signal(str)          # error message

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._stop_requested = False

        # params – set before start()
        self.host: str = ""
        self.port: int = 0
        self.mic_device: int | None = None
        self.samplerate: int = _DEFAULT_SAMPLERATE
        self.channels: int = _DEFAULT_CHANNELS

        self._mic: Optional[MicrophoneStream] = None

    @property
    def mic_level(self) -> float:
        return self._mic.level if self._mic else 0.0

    def start(self) -> None:
        self._stop_requested = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def request_stop(self) -> None:
        self._stop_requested = True

    def wait(self, timeout: float = 5.0) -> None:
        if self._thread:
            self._thread.join(timeout=timeout)
            self._thread = None

    # -- background thread -------------------------------------------------

    def _run(self) -> None:
        client = NfcpStreamClient(
            host=self.host,
            port=self.port,
            connect_timeout=10.0,
            read_timeout=60.0,
        )
        mic = MicrophoneStream(
            samplerate=self.samplerate,
            channels=self.channels,
            blocksize=1024,
            device=self.mic_device,
        )
        self._mic = mic

        try:
            # 1) connect + ping
            self.status_changed.emit("서버 연결 중 (NFCP)...", "#fa0")
            client.connect()
            if not client.ping():
                self.error_occurred.emit("서버 PING 실패")
                return
            self.status_changed.emit("서버 연결 완료, 스트리밍 시작...", "#fa0")

            # 2) stream start
            ev = client.stream_start(
                samplerate=self.samplerate,
                channels=self.channels,
            )
            if ev.status != 0:
                self.error_occurred.emit(f"STREAM_START 실패: {ev.text}")
                return

            # 3) mic start
            mic.start()
            self.status_changed.emit("실시간 인식 중...", "#0a0")

            samples_per_send = int(self.samplerate * _CHUNK_INTERVAL_SEC)
            accumulated: list[np.ndarray] = []
            acc_samples = 0

            # 4) streaming loop
            while not self._stop_requested:
                chunks = mic.drain(timeout=0.05)
                for chunk in chunks:
                    flat = chunk.flatten()
                    accumulated.append(flat)
                    acc_samples += flat.size

                if acc_samples < samples_per_send:
                    continue

                audio = np.concatenate(accumulated)
                pcm_bytes = float32_to_pcm_s16le(audio)
                accumulated = []
                acc_samples = 0

                ev = client.stream_chunk(pcm_bytes)
                if ev.status != 0:
                    self.error_occurred.emit(f"STREAM_CHUNK 오류: {ev.text}")
                    break
                if ev.event_code == STREAM_EVENT_PARTIAL:
                    self.partial_text.emit(ev.text, ev.sequence_no)
                elif ev.event_code == STREAM_EVENT_FINAL:
                    self.final_text.emit(ev.text, ev.sequence_no)

            # 5) stream end – send remaining audio with final request
            mic.stop()
            self._mic = None

            if client.connected:
                if accumulated:
                    audio = np.concatenate(accumulated)
                    pcm_bytes = float32_to_pcm_s16le(audio)
                    try:
                        client.stream_chunk(pcm_bytes)
                    except Exception:
                        pass

                try:
                    ev = client.stream_end()
                    if ev.status == 0 and ev.event_code == STREAM_EVENT_FINAL:
                        self.final_text.emit(ev.text, ev.sequence_no)
                except Exception:
                    pass

            self.status_changed.emit("중지됨", "#888")

        except ConnectionRefusedError:
            self.error_occurred.emit(f"서버 연결 거부: {self.host}:{self.port}")
        except ConnectionError as e:
            self.error_occurred.emit(f"연결 끊김: {e}")
        except Exception as e:
            self.error_occurred.emit(f"오류: {e}")
        finally:
            mic.stop()
            self._mic = None
            client.close()


# ═══════════════════════════════════════════════════════════════════════════
# Main Window
# ═══════════════════════════════════════════════════════════════════════════

class RealtimeAsrWindow(QMainWindow):
    """amadeus_orchestrator 실시간 ASR PySide6 윈도우."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("amadeus_orchestrator - Realtime ASR")
        self.setMinimumSize(640, 520)
        self.resize(720, 580)

        self._devices = list_input_devices()
        self._streaming = False
        self._finalized_lines: list[str] = []

        self._bridge = StreamingBridge()
        self._bridge.partial_text.connect(self._on_partial)
        self._bridge.final_text.connect(self._on_final)
        self._bridge.status_changed.connect(self._on_status)
        self._bridge.error_occurred.connect(self._on_error)

        self._level_timer = QTimer(self)
        self._level_timer.setInterval(33)  # ~30 fps
        self._level_timer.timeout.connect(self._poll_level)

        self._build_ui()

    # -- UI construction ---------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        # --- server settings ---
        srv_group = QGroupBox("서버 설정")
        srv_lay = QHBoxLayout(srv_group)

        srv_lay.addWidget(QLabel("호스트:"))
        self._edit_host = QLineEdit(_DEFAULT_HOST)
        self._edit_host.setMaximumWidth(160)
        srv_lay.addWidget(self._edit_host)

        srv_lay.addWidget(QLabel("포트:"))
        self._spin_port = QSpinBox()
        self._spin_port.setRange(1, 65535)
        self._spin_port.setValue(_DEFAULT_PORT)
        srv_lay.addWidget(self._spin_port)

        self._btn_ping = QPushButton("연결 테스트")
        self._btn_ping.clicked.connect(self._on_ping)
        srv_lay.addWidget(self._btn_ping)
        srv_lay.addStretch()
        root.addWidget(srv_group)

        # --- mic settings ---
        mic_group = QGroupBox("마이크 설정")
        mic_lay = QHBoxLayout(mic_group)

        mic_lay.addWidget(QLabel("장치:"))
        self._combo_mic = QComboBox()
        for dev in self._devices:
            api_name = sd.query_hostapis(dev["hostapi"])["name"]
            self._combo_mic.addItem(f"{dev['index']}: {dev['name']}  ({api_name})")
        mic_lay.addWidget(self._combo_mic, 1)
        root.addWidget(mic_group)

        # --- controls ---
        ctrl = QHBoxLayout()
        self._btn_start = QPushButton("시작")
        self._btn_start.setMinimumHeight(36)
        self._btn_start.clicked.connect(self._on_start)
        ctrl.addWidget(self._btn_start)

        self._btn_stop = QPushButton("중지")
        self._btn_stop.setMinimumHeight(36)
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self._on_stop)
        ctrl.addWidget(self._btn_stop)

        self._btn_clear = QPushButton("지우기")
        self._btn_clear.setMinimumHeight(36)
        self._btn_clear.clicked.connect(self._on_clear)
        ctrl.addWidget(self._btn_clear)
        root.addLayout(ctrl)

        # --- level gauge ---
        self._gauge = LevelGaugeWidget()
        root.addWidget(self._gauge)

        # --- status ---
        self._status_label = QLabel("대기 중")
        self._status_label.setStyleSheet("color: #888; font-size: 12px;")
        root.addWidget(self._status_label)

        # --- results ---
        result_group = QGroupBox("인식 결과")
        rl = QVBoxLayout(result_group)
        self._text_edit = QTextEdit()
        self._text_edit.setReadOnly(True)
        self._text_edit.setFont(QFont("Consolas", 11))
        self._text_edit.setStyleSheet(
            "background-color: #1e1e1e; color: #dcdcdc; border: 1px solid #444;"
        )
        rl.addWidget(self._text_edit)
        root.addWidget(result_group, 1)

        # --- partial preview ---
        self._partial_label = QLabel("")
        self._partial_label.setStyleSheet("color: #aaa; font-size: 11px; font-style: italic;")
        self._partial_label.setWordWrap(True)
        root.addWidget(self._partial_label)

    # -- UI helpers --------------------------------------------------------

    def _on_clear(self) -> None:
        self._finalized_lines.clear()
        self._text_edit.clear()

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._edit_host.setEnabled(enabled)
        self._spin_port.setEnabled(enabled)
        self._combo_mic.setEnabled(enabled)
        self._btn_ping.setEnabled(enabled)
        self._btn_start.setEnabled(enabled)
        self._btn_stop.setEnabled(not enabled)

    # -- slots -------------------------------------------------------------

    @Slot()
    def _on_ping(self) -> None:
        host = self._edit_host.text().strip()
        port = self._spin_port.value()
        client = NfcpStreamClient(host, port, connect_timeout=5.0, read_timeout=5.0)
        try:
            client.connect()
            ok = client.ping()
            client.close()
            if ok:
                self._status_label.setText(f"PING 성공 (NFCP): {host}:{port}")
                self._status_label.setStyleSheet("color: #0a0; font-size: 12px;")
            else:
                self._status_label.setText(f"PING 실패: 서버가 비정상 응답")
                self._status_label.setStyleSheet("color: #f00; font-size: 12px;")
        except Exception as e:
            client.close()
            self._status_label.setText(f"연결 실패: {e}")
            self._status_label.setStyleSheet("color: #f00; font-size: 12px;")

    @Slot()
    def _on_start(self) -> None:
        if self._streaming or not self._devices:
            if not self._devices:
                self._status_label.setText("입력 장치가 없습니다")
                self._status_label.setStyleSheet("color: #f00; font-size: 12px;")
            return

        self._set_controls_enabled(False)

        mic_idx = self._devices[self._combo_mic.currentIndex()]["index"]
        self._bridge.host = self._edit_host.text().strip()
        self._bridge.port = self._spin_port.value()
        self._bridge.mic_device = mic_idx
        self._bridge.samplerate = _DEFAULT_SAMPLERATE
        self._bridge.channels = _DEFAULT_CHANNELS

        self._streaming = True
        self._partial_label.setText("")
        self._bridge.start()
        self._level_timer.start()

    @Slot()
    def _on_stop(self) -> None:
        if not self._streaming:
            return
        self._bridge.request_stop()
        self._level_timer.stop()
        self._gauge.set_level(0.0)
        self._bridge.wait(timeout=8.0)
        self._streaming = False
        self._partial_label.setText("")
        self._set_controls_enabled(True)

    @Slot()
    def _poll_level(self) -> None:
        self._gauge.set_level(self._bridge.mic_level)

    def _refresh_text_edit(self, partial: str = "") -> None:
        """Rebuild text area: finalized lines + current partial."""
        lines = list(self._finalized_lines)
        if partial:
            lines.append(f"<span style='color:#88aaff;'>{partial}</span>")
        self._text_edit.setHtml("<br>".join(lines))
        sb = self._text_edit.verticalScrollBar()
        sb.setValue(sb.maximum())

    @Slot(str, int)
    def _on_partial(self, text: str, seq: int) -> None:
        if not text:
            return
        self._partial_label.setText(f"[인식 중 #{seq}]")
        self._refresh_text_edit(partial=text)

    @Slot(str, int)
    def _on_final(self, text: str, seq: int) -> None:
        if text:
            ts = time.strftime("%H:%M:%S")
            self._finalized_lines.append(f"<span style='color:#dcdcdc;'>[{ts}]</span> {text}")
        self._partial_label.setText("")
        self._refresh_text_edit()

    @Slot(str, str)
    def _on_status(self, message: str, color: str) -> None:
        self._status_label.setText(message)
        self._status_label.setStyleSheet(f"color: {color}; font-size: 12px;")

    @Slot(str)
    def _on_error(self, message: str) -> None:
        self._status_label.setText(f"오류: {message}")
        self._status_label.setStyleSheet("color: #f00; font-size: 12px;")
        if self._streaming:
            self._level_timer.stop()
            self._gauge.set_level(0.0)
            self._streaming = False
            self._partial_label.setText("")
            self._set_controls_enabled(True)

    # -- window lifecycle --------------------------------------------------

    def closeEvent(self, event):  # noqa: N802
        if self._streaming:
            self._bridge.request_stop()
            self._level_timer.stop()
            self._bridge.wait(timeout=3.0)
        event.accept()


# ═══════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════

def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = RealtimeAsrWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
