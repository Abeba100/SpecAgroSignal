import tempfile
import unittest
from unittest.mock import patch
from parser import Parser
from emulator import Emulator, PHASES
from outbox import Outbox
from transport import SerialTransport


class AdapterTests(unittest.TestCase):
    def test_partial_frames_and_units(self):
        p = Parser('ascii-weight')
        self.assertEqual(p.feed(b'WT,+001'), [])
        self.assertAlmostEqual(p.feed(b'23.4,kg\r\n')[0][1].kg, 123.4)
        self.assertAlmostEqual(p.feed(b'10 lb\r')[0][1].kg, 4.5359237)
        self.assertEqual(p.feed(b'\x02-10 kg\x03')[0][1].kg, -10)

    def test_unknown_data_never_becomes_weight(self):
        p = Parser('ascii-weight')
        for frame in (b'TMR3610\r', b'2026-09-07 300 kg\r', b'OVERLOAD\n', b'nan kg\n', b'\xff\r'):
            self.assertIsNone(p.feed(frame)[0][1])
        self.assertEqual(p.rejected, 5)
        p.feed(b'a' * 9000)
        self.assertEqual(len(p.buffer), 0)

    def test_raw_does_not_parse(self):
        self.assertIsNone(Parser('raw').feed(b'123 kg\r')[0][1])

    def test_full_cycle_is_smooth(self):
        emulator = Emulator(180, seed=3)
        samples = [emulator.sample(i) for i in range(180)]
        self.assertEqual(set(s['phase'] for s in samples), set(PHASES))
        self.assertLess(max(abs(a['weight_kg']-b['weight_kg']) for a,b in zip(samples,samples[1:])), 200)
        self.assertLess(samples[-1]['weight_kg'], 45)
        self.assertTrue(any(x['actual'] != x['plan'] for x in samples[-1]['ingredients']))

    def test_outbox_survives_restart_until_ack(self):
        with tempfile.TemporaryDirectory() as path:
            queue = Outbox(path+'/queue.sqlite')
            queue.add('telemetry','1')
            queue.add('telemetry','2')
            queue.db.close()
            queue = Outbox(path+'/queue.sqlite')
            self.assertEqual(queue.count(), 2)
            queue.ack(queue.first()[0])
            self.assertEqual(queue.first()[2], '2')
            queue.db.close()

    @patch('transport.serial.Serial')
    def test_transport_is_receive_only(self, factory):
        connection = factory.return_value
        connection.read.return_value = b'123 kg\r'
        transport = SerialTransport('COM8', 19200, 'E', 2)
        self.assertEqual(transport.read(), b'123 kg\r')
        self.assertFalse(connection.dtr)
        self.assertFalse(connection.rts)
        connection.write.assert_not_called()
        self.assertEqual(connection.baudrate, 19200)
        self.assertEqual(connection.parity, 'E')
        transport.close()


if __name__ == '__main__':
    unittest.main()
