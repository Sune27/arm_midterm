"""
serial_link.py - Lop OOP giao tiep UART JSON Lines voi PC (khong chan vong lap).
"""

import json
import sys
import uselect


class SerialLink:
    """Doc/ghi ban tin JSON qua USB Serial theo tung dong ket thuc bang '\\n'."""

    def __init__(self):
        self._poll = uselect.poll()
        self._poll.register(sys.stdin, uselect.POLLIN)
        self._buffer = ""

    def read_command(self):
        """Doc non-blocking. Tra ve dict JSON neu du 1 dong, nguoc lai None."""
        while self._poll.poll(0):
            ch = sys.stdin.read(1)
            if not ch:
                break
            if ch == "\n":
                line = self._buffer.strip()
                self._buffer = ""
                if line:
                    try:
                        return json.loads(line)
                    except ValueError:
                        self.send_event("ERROR", message="Invalid JSON")
                        return None
            elif ch != "\r":
                if len(self._buffer) < 512:
                    self._buffer += ch
        return None

    def send_event(self, event_name, **kwargs):
        """Gui ban tin su kien JSON ve PC."""
        payload = {"event": event_name}
        payload.update(kwargs)
        print(json.dumps(payload))
