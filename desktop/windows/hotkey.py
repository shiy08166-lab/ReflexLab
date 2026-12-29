"""Receive a single system hotkey. The Tk thread handles all window changes."""

import os
import queue
import threading


class Hotkey:
    def __init__(self):
        self.messages = queue.SimpleQueue()
        self.closed = threading.Event()
        self.thread = None
        if os.name == "nt":
            self.thread = threading.Thread(target=self._listen, daemon=True)
            self.thread.start()
        else:
            self.messages.put("unavailable")

    def _listen(self):
        import ctypes
        from ctypes import wintypes

        api = ctypes.windll.user32
        msg = wintypes.MSG()
        # Create the message queue before close() can post WM_QUIT.
        api.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        if self.closed.is_set() or not api.RegisterHotKey(None, 1, 0x4003, 0x20):
            self.messages.put("unavailable")
            return
        try:
            self.messages.put("ready")
            while (
                not self.closed.is_set()
                and api.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0
            ):
                if msg.message == 0x0312 and msg.wParam == 1:
                    self.messages.put("show")
        finally:
            api.UnregisterHotKey(None, 1)

    def close(self):
        self.closed.set()
        if self.thread and self.thread.is_alive():
            import ctypes

            ctypes.windll.user32.PostThreadMessageW(self.thread.native_id, 0x0012, 0, 0)
            self.thread.join(timeout=0.5)
