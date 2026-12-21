import logging
import time

import pytest

from syct import Timer


def test_no_logger_registry_leak_for_dynamic_names():
    before = set(logging.Logger.manager.loggerDict.keys())
    for i in range(50):
        t = Timer(f"dynamic-ephemeral-timer-{i}", silent=True)
        t.stop()
    after = set(logging.Logger.manager.loggerDict.keys())
    new_loggers = after - before
    assert new_loggers <= {Timer.DEFAULT_LOGGER_NAME}


def test_no_duplicate_logs_and_not_suppressed_by_root_logger(capsys):
    root_logger = logging.getLogger()
    orig_root_level = root_logger.level
    root_records = []

    class ListHandler(logging.Handler):
        def emit(self, record):
            root_records.append(record)

    root_handler = ListHandler()
    root_logger.addHandler(root_handler)
    root_logger.setLevel(logging.WARNING)

    syct_logger = logging.getLogger(Timer.DEFAULT_LOGGER_NAME)
    orig_handlers = list(syct_logger.handlers)
    orig_propagate = syct_logger.propagate
    orig_level = syct_logger.level
    syct_logger.handlers.clear()
    syct_logger.setLevel(logging.NOTSET)

    try:
        t = Timer("Isolated", log_level=logging.INFO)
        # Even with a root WARNING handler present, syct attaches its own handler
        # and does not propagate duplicate records to root.
        assert len(syct_logger.handlers) == 1
        assert not syct_logger.propagate
        t.stop()
        assert root_records == []
        stderr = capsys.readouterr().err
        assert "Started Timer for Isolated" in stderr
        assert "Isolated took" in stderr
    finally:
        root_logger.removeHandler(root_handler)
        root_logger.setLevel(orig_root_level)
        syct_logger.handlers[:] = orig_handlers
        syct_logger.propagate = orig_propagate
        syct_logger.setLevel(orig_level)


def test_interleaved_debug_and_warning_timers_do_not_drop_debug(capture_logs):
    with capture_logs(level=logging.DEBUG) as logs:
        t_debug = Timer("DebugTimer", log_level=logging.DEBUG)
        t_warn = Timer("WarnTimer", log_level=logging.WARNING)
        t_warn.stop()
        t_debug.stop()

    joined = "\n".join(logs.output)
    assert "DEBUG:syct:Started Timer for DebugTimer" in joined
    assert "DEBUG:syct:DebugTimer took" in joined
    assert "WARNING:syct:Started Timer for WarnTimer" in joined
    assert "WARNING:syct:WarnTimer took" in joined


def test_custom_logger_is_not_mutated():
    custom = logging.getLogger("test.custom_unmodified")
    custom.setLevel(logging.ERROR)
    orig_handlers = list(custom.handlers)

    t = Timer("CustomLoggerTimer", logger=custom, log_level=logging.INFO)
    t.stop()

    assert custom.level == logging.ERROR
    assert custom.handlers == orig_handlers


def test_get_default_timestamp_uses_wall_clock(monkeypatch: pytest.MonkeyPatch):
    calls = []

    def fake_localtime(*args):
        calls.append(args)
        return time.struct_time((2026, 12, 21, 14, 30, 45, 0, 355, 0))

    monkeypatch.setattr("syct.timer_module.localtime", fake_localtime)
    ts = Timer.get_default_timestamp()
    assert calls == [()]
    assert ts == "14:30:45 -"
