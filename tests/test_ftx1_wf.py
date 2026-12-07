from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from ftx1_wf import FRAME_LEN, _Demux, parse_wf


def frame(seq=0, freq=7116000, span_idx=7, mode='1', levels=None):
    """Synthetic WF frame from the documented 416-byte layout."""
    if levels is None:
        levels = [0] * 400
    body = bytes(0x3E + (v & 0x3F) for v in levels)
    head = ('WF%02X%09d%d%s' % (seq & 0xFF, freq, span_idx, mode)).encode('ascii')
    msg = head + body + b';'
    assert len(msg) == FRAME_LEN
    return msg


class Ftx1WfTests(unittest.TestCase):
    def test_parse_valid_frame(self):
        levels = [0, 63] + [10] * 398
        f = parse_wf(frame(seq=5, freq=7116000, span_idx=7, mode='1', levels=levels))
        self.assertIsNotNone(f)
        self.assertEqual(f['seq'], 5)
        self.assertEqual(f['freq_hz'], 7116000)
        self.assertEqual(f['span_hz'], 200000)      # 200 kHz
        self.assertEqual(f['mode'], '1')
        self.assertEqual(len(f['levels']), 400)
        self.assertEqual(f['levels'][0], 0)
        self.assertEqual(f['levels'][1], 63)

    def test_all_spans(self):
        expect = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
        for idx, khz in enumerate(expect):
            f = parse_wf(frame(span_idx=idx))
            self.assertEqual(f['span_hz'], khz * 1000)

    def test_rejects_bad_length_and_body(self):
        self.assertIsNone(parse_wf(b'WF00;'))
        msg = bytearray(frame())
        msg[20] = 0x20                              # below '>'
        self.assertIsNone(parse_wf(bytes(msg)))
        msg = bytearray(frame())
        msg[-1] = 0x00                              # no ';'
        self.assertIsNone(parse_wf(bytes(msg)))

    def test_demux_splits_frames_and_cat(self):
        d = _Demux()
        f1, f2 = frame(seq=1), frame(seq=2)
        frames, texts = d.feed(f1[:100] + f1[100:] + f2 + b'WF0;')
        self.assertEqual([x['seq'] for x in frames], [1, 2])
        self.assertIn(b'WF0;', texts)
        self.assertEqual(d.garbage, 0)

    def test_demux_survives_garbage_prefix(self):
        d = _Demux()
        frames, texts = d.feed(b'\r\n\x00' + frame(seq=9) + b'?;')
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0]['seq'], 9)
        self.assertIn(b'?;', texts)


if __name__ == '__main__':
    unittest.main()
