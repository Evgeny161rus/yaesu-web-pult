"""WSJT-X UDP compatibility: QSOLogged must use the standard field order.

The WSJT-X `NetworkMessage.hpp` order for type 5 is:
date_time_off, dx_call, dx_grid, tx_freq, mode, rst_sent, rst_rcvd,
tx_power, comments, name, date_time_on, operator_call, my_call, my_grid.
"""
import datetime as dt
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

try:
    import ft8  # noqa: E402
    _HAVE_FT8 = True
except ImportError:
    ft8 = None
    _HAVE_FT8 = False


def _qstring(data, pos):
    length = struct.unpack_from(">I", data, pos)[0]
    pos += 4
    return data[pos:pos + length].decode("utf-8"), pos + length


def _qdatetime(data, pos):
    # QDate (qint64 julian day) + QTime (quint32 ms since midnight) + timespec (quint8)
    jd, ms, spec = struct.unpack_from(">qIB", data, pos)
    value = dt.datetime(1970, 1, 1) + dt.timedelta(days=jd - 2440588, milliseconds=ms)
    return value, spec, pos + 13


class WsjtxUdpTests(unittest.TestCase):
    def setUp(self):
        if not _HAVE_FT8:
            self.skipTest("numpy/sounddevice not available")

    def test_qso_logged_follows_wsjtx_field_order(self):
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
        self.assertEqual((magic, schema, ptype), (0xADBCCBDA, 2, 5))

        pos = 12
        ident, pos = _qstring(data, pos)
        off, off_spec, pos = _qdatetime(data, pos)   # Date & Time Off идёт первым
        call, pos = _qstring(data, pos)
        grid, pos = _qstring(data, pos)
        freq = struct.unpack_from(">Q", data, pos)[0]
        pos += 8
        mode, pos = _qstring(data, pos)
        rst_sent, pos = _qstring(data, pos)
        rst_rcvd, pos = _qstring(data, pos)
        pwr, pos = _qstring(data, pos)
        comment, pos = _qstring(data, pos)
        name, pos = _qstring(data, pos)
        on, on_spec, pos = _qdatetime(data, pos)     # Date & Time On — перед operator
        operator, pos = _qstring(data, pos)
        my_call, pos = _qstring(data, pos)
        my_grid, pos = _qstring(data, pos)

        self.assertEqual(ident, "FTX1-PULT")
        self.assertEqual((off_spec, on_spec), (1, 1))
        self.assertEqual(off, dt.datetime(2026, 11, 28, 21, 9, 59))
        self.assertEqual(on, dt.datetime(2026, 11, 28, 21, 9, 29))
        self.assertEqual((call, grid, freq, mode), ("R3DQK", "KO95", 7075500, "FT8"))
        self.assertEqual((rst_sent, rst_rcvd, pwr, comment), ("-11", "-17", "50", "test"))
        self.assertEqual((operator, my_call, my_grid), ("R6AAF", "R6AAF", "KN94"))
        self.assertEqual(pos, len(data), "trailing fields after my_grid are not allowed")
