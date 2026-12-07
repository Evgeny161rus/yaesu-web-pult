"""FTX-1 WF (Scope Stream) — аппаратный водопад для Yaesu Web Pult.

Прошивка FTX-1 с патчем Scope Stream отдаёт кадры водопада на CAT-2
(Standard COM Port, обычно 115200 бод):

    "WF" + seq(2 hex) + freq(9 dec) + span(1) + mode(1)
         + 400 байт '>'..'}' + ';'

Уровень = байт - 0x3E (0..63).  ``WF;`` -> ``WF<0..9>;``; ``WF0;`` — стоп;
``WF1..9;`` — поток каждые N-й обзор (1 ~24 fps, 2 ~12 fps).

Модуль только читает поток и не управляет PTT: RTS/DTR снимаются до
открытия порта, чтобы Standard-порт не включил передачу.
"""
from __future__ import annotations

import logging
import re
import threading
import time

import serial
from serial.tools import list_ports

log = logging.getLogger("ftx1wf")

FRAME_LEN = 416
BODY_MIN, BODY_MAX = 0x3E, 0x7D          # '>' .. '}'
SPAN_KHZ = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)
_HEADER_RE = re.compile(rb"WF([0-9A-F]{2})([0-9]{9})([0-9])([0-9A-FJHI])")
_WF_ANSWER_RE = re.compile(rb"WF[0-9];")


def parse_wf(msg: bytes):
    """Разобрать 416-байтный кадр WF. Возвращает dict или None."""
    if len(msg) != FRAME_LEN or msg[-1:] != b";":
        return None
    m = _HEADER_RE.fullmatch(msg, 0, 15)
    if not m:
        return None
    raw = msg[15:415]
    if len(raw) != 400 or any(b < BODY_MIN or b > BODY_MAX for b in raw):
        return None
    span_idx = int(m.group(3))
    return {
        "seq": int(m.group(1), 16),
        "freq_hz": int(m.group(2)),
        "span_hz": (SPAN_KHZ[span_idx] if span_idx < len(SPAN_KHZ) else 0) * 1000,
        "mode": m.group(4).decode("ascii"),
        "levels": bytes(b - BODY_MIN for b in raw),
    }


class _Demux:
    """Делит поток на кадры WF и текстовые ответы CAT (по ';')."""

    def __init__(self):
        self.buf = bytearray()
        self.garbage = 0

    def feed(self, chunk: bytes):
        self.buf.extend(chunk)
        frames, texts = [], []
        while True:
            i = self.buf.find(b";")
            if i < 0:
                if len(self.buf) > FRAME_LEN * 4:
                    del self.buf[:-FRAME_LEN]
                    self.garbage += 1
                break
            msg = bytes(self.buf[:i + 1])
            del self.buf[:i + 1]
            if len(msg) == FRAME_LEN and msg.startswith(b"WF"):
                fr = parse_wf(msg)
                if fr:
                    frames.append(fr)
                else:
                    self.garbage += 1
                continue
            if len(msg) > FRAME_LEN:
                fr = parse_wf(msg[-FRAME_LEN:])
                if fr:
                    frames.append(fr)
                else:
                    self.garbage += 1
                continue
            texts.append(msg)
        return frames, texts


class Ftx1Wf:
    """Фоновый читатель WF-потока с CAT-2."""

    def __init__(self, port: str = "", baud: int = 115200, rate: int = 2,
                 cat_port: str = "", on_frame=None, on_status=None):
        self.port = (port or "").strip()
        self.baud = int(baud or 115200)
        self.rate = max(1, min(9, int(rate or 2)))
        self.cat_port = (cat_port or "").strip()
        self.on_frame = on_frame
        self.on_status = on_status
        self._stop = threading.Event()
        self._thread = None
        self._ser = None
        self.running = False
        self.port_used = ""
        self.stopbits_used = serial.STOPBITS_TWO
        self.frames = 0
        self.garbage = 0

    # ---- управление
    def start(self):
        self._thread = threading.Thread(target=self._run, name="ftx1-wf", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(1.2)
        self._close()
        self.running = False

    # ---- служебное
    def _status(self, state: str, reason: str = ""):
        if self.on_status:
            try:
                self.on_status(state, reason)
            except Exception:
                pass

    def _open(self, port: str, stopbits: int):
        ser = serial.Serial()
        ser.port = port
        ser.baudrate = self.baud
        ser.bytesize = serial.EIGHTBITS
        ser.parity = serial.PARITY_NONE
        ser.stopbits = stopbits
        ser.timeout = 0.2
        ser.write_timeout = 0.5
        ser.rtscts = False
        ser.dsrdtr = False
        # КРИТИЧНО: не дёргать PTT линиями RTS/DTR до открытия порта.
        ser.rts = False
        ser.dtr = False
        ser.open()
        try:
            ser.setRTS(False)
            ser.setDTR(False)
        except Exception:
            pass
        return ser

    def _close(self):
        ser, self._ser = self._ser, None
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass

    def _candidates(self):
        if self.port:
            return [self.port]
        out = []
        try:
            for p in sorted(list_ports.comports(), key=lambda x: x.device):
                dev = p.device
                if self.cat_port and dev.upper() == self.cat_port.upper():
                    continue
                desc = (p.description or "").lower()
                if "standard" in desc:
                    out.insert(0, dev)
                elif ("cp210" in desc or "silicon labs" in desc
                      or p.vid == 0x10C4):
                    out.append(dev)
        except Exception as e:
            log.debug("FTX-1 WF: список портов: %s", e)
        return out

    def _probe(self, port: str):
        """Проверить порт: ответ WF<0..9>; или валидный кадр. -> stopbits|None."""
        for stopbits in (serial.STOPBITS_TWO, serial.STOPBITS_ONE):
            if self._stop.is_set():
                return None
            ser = None
            try:
                ser = self._open(port, stopbits)
                ser.reset_input_buffer()
                ser.write(b"WF;")
                end = time.monotonic() + 0.9
                buf = bytearray()
                while time.monotonic() < end and not self._stop.is_set():
                    chunk = ser.read(512)
                    if not chunk:
                        continue
                    buf.extend(chunk)
                    while True:
                        i = buf.find(b";")
                        if i < 0:
                            break
                        msg = bytes(buf[:i + 1])
                        del buf[:i + 1]
                        if _WF_ANSWER_RE.fullmatch(msg):
                            return stopbits
                        if len(msg) == FRAME_LEN and msg.startswith(b"WF") and parse_wf(msg):
                            return stopbits
            except Exception as e:
                log.debug("FTX-1 WF: проба %s 8N%d: %s", port, 2 if stopbits == 2 else 1, e)
            finally:
                if ser is not None:
                    try:
                        ser.close()
                    except Exception:
                        pass
        return None

    # ---- основной цикл
    def _run(self):
        self._status("starting", "")
        port, stopbits = None, None
        cands = self._candidates()
        if not cands:
            self._status("unavailable",
                         "FTX-1 WF: не найден Standard COM Port (CAT-2). "
                         "Проверьте кабель и CAT-2 RATE = 115200.")
            return
        for cand in cands:
            if self._stop.is_set():
                return
            stopbits = self._probe(cand)
            if stopbits is not None:
                port = cand
                break
        if port is None:
            self._status("unavailable",
                         "FTX-1 WF: порт CAT-2 найден, но поток WF не отвечает "
                         "(CAT-2 RATE должен быть 115200, прошивка — с Scope Stream).")
            return
        self.port_used, self.stopbits_used = port, stopbits
        try:
            ser = self._open(port, stopbits)
        except Exception as e:
            self._status("unavailable", f"FTX-1 WF: не открыть {port}: {e}")
            return
        self._ser = ser
        demux = _Demux()
        try:
            ser.reset_input_buffer()
            ser.write(f"WF{self.rate};".encode())
            self.running = True
            log.info("FTX-1 WF: поток с %s @ %d бод, 8N%d, WF%d",
                     port, self.baud, 2 if stopbits == serial.STOPBITS_TWO else 1, self.rate)
            last_data = time.monotonic()
            last_ping = last_data
            while not self._stop.is_set():
                chunk = ser.read(512)
                if chunk:
                    last_data = time.monotonic()
                    frames, _texts = demux.feed(chunk)
                    for fr in frames:
                        self.frames += 1
                        if self.on_frame:
                            try:
                                self.on_frame(fr["freq_hz"], fr["span_hz"], fr["levels"])
                            except Exception as e:
                                log.debug("FTX-1 WF: callback кадра: %s", e)
                    continue
                now = time.monotonic()
                # поток молчит (TX или сбой) — раз в 2 с мягко просим снова
                if now - last_data > 3.0 and now - last_ping > 2.0:
                    last_ping = now
                    try:
                        ser.write(f"WF{self.rate};".encode())
                    except Exception as e:
                        # A busy CAT-2 port during TX is not a reason to kill
                        # the RF waterfall; keep reading and retry next time.
                        log.warning("FTX-1 WF: ping: %s", e)
        except Exception as e:
            if not self._stop.is_set():
                self._status("unavailable", f"FTX-1 WF: {e}")
        finally:
            try:
                ser.write(b"WF0;")
            except Exception:
                pass
            self._close()
            self.running = False
            self.garbage = demux.garbage
            if self._stop.is_set():
                self._status("off", "")
