"""Regression tests for the FT8 duplicate-log guard.

After a completed QSO the station often sends a final 73/RR73 addressed to us.
If the auto-sequencer has already started CQ, that frame used to be treated as
a new CQ reply, producing a second (and third, ...) ADIF record for the same
contact.
"""
import os
import sys
import time

import pytest

pytest.importorskip("numpy")
pytest.importorskip("sounddevice")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

import ft8  # noqa: E402


def make_ft8():
    f = ft8.Ft8Desk.__new__(ft8.Ft8Desk)
    f.qso = None
    f.tx_enable = True
    f.auto_seq = True
    f.tx_msg = "CQ R6AAF KN94"
    f.st = type("St", (), {"cfg": {}})()
    f.recent_worked = {}
    f.rx_hz = 1500
    f.tx_par = 0
    f.tries = 0
    f.my_call = lambda: "R6AAF"
    f._dx_of = lambda w: w[1] if len(w) > 1 else ""
    return f


def frame(text):
    return {"text": text, "par": 0, "snr": -10, "f": 1500, "tags": []}


def test_recent_call_is_not_restarted():
    f = make_ft8()
    f.recent_worked = {"R3DQK": time.time()}
    f._sequence([frame("R6AAF R3DQK 73")], 0)
    assert f.qso is None


def test_trailing_73_does_not_start_new_qso():
    f = make_ft8()
    f._sequence([frame("R6AAF R3DQK 73")], 0)
    assert f.qso is None


def test_trailing_rr73_does_not_start_new_qso():
    f = make_ft8()
    f._sequence([frame("R6AAF R3DQK RR73")], 0)
    assert f.qso is None



