from contextlib import contextmanager
import logging
from typing import Iterator, List, Union

import pytest

from syct import Timer


class FakeClock:
    """Deterministic monotonic clock for patching syct.timer_module.default_timer."""

    def __init__(self, start: float = 1000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _ListHandler(logging.Handler):
    def __init__(self, records: List[logging.LogRecord]):
        super().__init__()
        self._records = records

    def emit(self, record: logging.LogRecord) -> None:
        self._records.append(record)


class LogCapture:
    """Container for captured log records with formatted message helpers."""

    def __init__(self, records: List[logging.LogRecord]):
        self.records = records

    @property
    def output(self) -> List[str]:
        return [
            f"{record.levelname}:{record.name}:{record.getMessage()}"
            for record in self.records
        ]


@pytest.fixture
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    clock = FakeClock()
    monkeypatch.setattr("syct.timer_module.default_timer", clock)
    return clock


@pytest.fixture
def capture_logs():
    """Capture logs emitted to a logger (default: syct) regardless of propagate."""

    @contextmanager
    def _capture(
        logger_or_name: Union[str, logging.Logger] = Timer.DEFAULT_LOGGER_NAME,
        level: int = logging.INFO,
    ) -> Iterator[LogCapture]:
        logger = (
            logging.getLogger(logger_or_name)
            if isinstance(logger_or_name, str)
            else logger_or_name
        )
        orig_handlers = list(logger.handlers)
        orig_level = logger.level
        orig_propagate = logger.propagate

        records: List[logging.LogRecord] = []
        handler = _ListHandler(records)
        logger.handlers[:] = [handler]
        logger.setLevel(level)
        logger.propagate = False
        try:
            yield LogCapture(records)
        finally:
            logger.handlers[:] = orig_handlers
            logger.setLevel(orig_level)
            logger.propagate = orig_propagate

    return _capture
