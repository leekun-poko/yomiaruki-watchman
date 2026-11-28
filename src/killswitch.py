import os, signal

class StoppedByKillSwitch(Exception):
    pass

class KillSwitch:
    """Checked before every step. Two signals: a STOP file, or SIGINT/SIGTERM."""
    def __init__(self, stop_file):
        self.stop_file = stop_file
        self.signal_received = None
        def handler(signum, frame):
            self.signal_received = signum
        try:
            signal.signal(signal.SIGINT, handler)
            signal.signal(signal.SIGTERM, handler)
        except (ValueError, OSError):
            pass  # not in main thread (tests) - STOP file still works

    def is_stopped(self):
        return self.signal_received is not None or os.path.exists(self.stop_file)

    def check(self):
        if self.signal_received is not None:
            raise StoppedByKillSwitch(f"signal {self.signal_received}")
        if os.path.exists(self.stop_file):
            raise StoppedByKillSwitch("STOP file present")
