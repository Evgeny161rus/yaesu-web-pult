"""WSJT-X UDP compatibility: QSOLogged must use the standard field order.

Regression test for the non-standard layout that made third-party consumers
(HAMLOG Agent, JTAlert, Log4OM, GridTracker, hamlog-bridge) fail.
"""
import datetime as dt
import os
import struct
import sys

import pytest

pytest.importorskip("numpy")
pytest.importorskip("sounddevice")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

import ft8  # noqa: E402


def qstring(data, pos):
    length = struct.unpack_from(">I", data, pos)[0]
    pos += 4
    return data[pos:pos + length].decode("utf-8"), pos + length


def qdatetime(data, pos):
    # QDate (qint64 julian day) + QTime (quint32 ms since midnight) + timespec (quint8)
    jd, ms, spec = struct.unpack_from(">qIB", data, pos)
    value = dt.datetime(1970, 1, 1) + dt.timedelta(days=jd - 2440588, milliseconds=ms)
    return value, spec, pos + 13


def test_qso_logged_follows_wsjtx_field_order():
    class Sock:
        data = b""

        def sendto(self, data, addr):
            self.data = data

    u = ft8.WsjtxUdp()
    u.sock.close()
    u.sock = Sock()
    q = {
        "call": "R3DQK", "grid": "KO95", "freq": 7075500, "mode": "FT8",
        "rst_sent": "-11", "rst_rcvd": "-17", "pwr": "50", "comment": "test",
        "name": "", "on": dt.datetime(2026, 11, 28, 21, 9, 29),
        "off": dt.datetime(2026, 11, 28, 21, 9, 59), "operator": "R6AAF",
        "my_call": "R6AAF", "my_grid": "KN94",
    }
    u.qso_logged("127.0.0.1", 2237, q)
    data = u.sock.data

    magic, schema, ptype = struct.unpack_from(">III", data, 0)
    assert (magic, schema, ptype) == (0xADBCCBDA, 2, 5)

    pos = 12
    ident, pos = qstring(data, pos)
    off, off_spec, pos = qdatetime(data, pos)   # Date & Time Off идёт первым
    call, pos = qstring(data, pos)
    grid, pos = qstring(data, pos)
    freq = struct.unpack_from(">Q", data, pos)[0]
    pos += 8
    mode, pos = qstring(data, pos)
    rst_sent, pos = qstring(data, pos)
    rst_rcvd, pos = qstring(data, pos)
    pwr, pos = qstring(data, pos)
    comment, pos = qstring(data, pos)
    name, pos = qstring(data, pos)
    on, on_spec, pos = qdatetime(data, pos)     # Date & Time On — перед operator
    operator, pos = qstring(data, pos)
    my_call, pos = qstring(data, pos)
    my_grid, pos = qstring(data, pos)

    assert ident == "FTX1-PULT"
    assert off_spec == 1 and on_spec == 1
    assert off == dt.datetime(2026, 11, 28, 21, 9, 59)
    assert on == dt.datetime(2026, 11, 28, 21, 9, 29)
    assert (call, grid, freq, mode) == ("R3DQK", "KO95", 7075500, "FT8")
    assert (rst_sent, rst_rcvd, pwr, comment) == ("-11", "-17", "50", "test")
    assert (operator, my_call, my_grid) == ("R6AAF", "R6AAF", "KN94")
    assert pos == len(data), "packet has trailing fields; standard QSOLogged ends after my_grid"
