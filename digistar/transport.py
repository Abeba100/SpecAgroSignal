"""Serial transport is deliberately independent from parsing and MQTT."""
import time
import serial


class SerialTransport:
    def __init__(self, port, baudrate=9600, parity="N", stopbits=1, bytesize=8):
        self.settings = dict(port=port, baudrate=int(baudrate), parity=parity,
                             stopbits=float(stopbits), bytesize=int(bytesize), timeout=0.25,
                             rtscts=False, dsrdtr=False, xonxoff=False)
        self.connection = None
        self.next_retry = 0
        self.backoff = 1
        self.error = ""
        self.bytes_received = 0

    def read(self):
        if time.monotonic() < self.next_retry:
            return b""
        try:
            if self.connection is None:
                # Set handshake pins before opening. Never write to the terminal.
                self.connection = serial.Serial()
                for key, value in self.settings.items():
                    setattr(self.connection, key, value)
                self.connection.dtr = False
                self.connection.rts = False
                self.connection.open()
                self.error = ""
                self.backoff = 1
            chunk = self.connection.read(512)
            self.bytes_received += len(chunk)
            return chunk
        except (serial.SerialException, OSError, ValueError) as exc:
            self.error = str(exc)
            self.close()
            self.next_retry = time.monotonic() + self.backoff
            self.backoff = min(self.backoff * 2, 30)
            return b""

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None
