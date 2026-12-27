from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal, Slot


class Tasks(QObject):
    """Run work in a thread, then call cb(result, error) on the GUI thread."""
    _done = Signal(object, object, object)

    def __init__(self, workers=4):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self._done.connect(self._deliver)

    def run(self, fn, cb=None):
        def job():
            result, error = None, None
            try:
                result = fn()
            except Exception as exc:
                error = exc
            try:
                self._done.emit(cb, result, error)
            except RuntimeError:
                pass  # application is closing
        try:
            self.pool.submit(job)
        except RuntimeError:
            pass

    @Slot(object, object, object)
    def _deliver(self, cb, result, error):
        if cb:
            cb(result, error)

    def shutdown(self):
        self.pool.shutdown(wait=False, cancel_futures=True)