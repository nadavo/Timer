import logging

import pytest

from syct import Timer


def test_autostart_live_elapsed_and_stop(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        t = Timer("Job")
        assert t.running
        assert not t.paused
        fake_clock.advance(1.25)
        assert t.elapsed == pytest.approx(1.25)
        fake_clock.advance(0.75)
        returned = t.stop()

    assert not t.running
    assert returned == pytest.approx(2.0)
    assert t.elapsed == pytest.approx(2.0)
    fake_clock.advance(10.0)
    assert t.elapsed == pytest.approx(2.0)
    assert logs.output == [
        "INFO:syct:Started Timer for Job",
        "INFO:syct:Job took 2.00 seconds to complete",
    ]


def test_double_stop_is_idempotent(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        t = Timer("Once")
        fake_clock.advance(3.0)
        first = t.stop()
        end_time = t._end_time
        fake_clock.advance(5.0)
        second = t.stop()

    assert first == pytest.approx(3.0)
    assert second == pytest.approx(3.0)
    assert t._end_time == end_time
    assert len(logs.output) == 2


def test_autostart_false_and_invalid_transitions(fake_clock):
    t = Timer("Lazy", autostart=False, silent=True)
    assert not t.running
    assert not t.paused
    assert t.elapsed == 0.0

    with pytest.raises(RuntimeError):
        t.stop()
    with pytest.raises(RuntimeError):
        t.pause()
    with pytest.raises(RuntimeError):
        t.resume()
    with pytest.raises(RuntimeError):
        t.lap()

    t.start()
    with pytest.raises(RuntimeError):
        t.start()
    fake_clock.advance(1.5)
    assert t.stop() == pytest.approx(1.5)


def test_pause_resume_and_stop_while_paused(fake_clock):
    t = Timer("Pausable", silent=True)
    fake_clock.advance(2.0)
    paused_at = t.pause()
    assert paused_at == pytest.approx(2.0)
    assert t.paused
    assert not t.running

    with pytest.raises(RuntimeError):
        t.pause()
    with pytest.raises(RuntimeError):
        t.start()

    fake_clock.advance(10.0)  # excluded while paused
    assert t.elapsed == pytest.approx(2.0)

    t.resume()
    assert t.running
    assert not t.paused
    fake_clock.advance(3.0)
    t.pause()
    fake_clock.advance(5.0)  # excluded while paused
    final = t.stop()
    assert final == pytest.approx(5.0)
    assert not t.paused
    assert not t.running


def test_lap_recording_and_logging(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        t = Timer("Pipeline")
        fake_clock.advance(1.0)
        lap1 = t.lap("load")
        fake_clock.advance(2.5)
        lap2 = t.lap()
        fake_clock.advance(0.5)
        total = t.stop()

    assert lap1 == pytest.approx(1.0)
    assert lap2 == pytest.approx(2.5)
    assert t.laps == pytest.approx([1.0, 2.5])
    assert total == pytest.approx(4.0)
    assert logs.output == [
        "INFO:syct:Started Timer for Pipeline",
        "INFO:syct:Pipeline [lap 1: load] took 1.00 seconds (total: 1.00 seconds)",
        "INFO:syct:Pipeline [lap 2] took 2.50 seconds (total: 3.50 seconds)",
        "INFO:syct:Pipeline took 4.00 seconds to complete",
    ]


def test_reset_and_restart(fake_clock):
    t = Timer("Reusable", silent=True)
    fake_clock.advance(2.0)
    t.lap()
    t.stop()

    t.reset()
    assert not t.running
    assert t.elapsed == 0.0
    assert t.laps == []

    t.restart()
    assert t.running
    fake_clock.advance(0.5)
    assert t.stop() == pytest.approx(0.5)


def test_silent_and_log_start_false(fake_clock, capture_logs):
    custom_logger = logging.getLogger("test.silent_flags")

    with capture_logs(custom_logger, level=logging.DEBUG) as silent_logs:
        t = Timer("Quiet", logger=custom_logger, silent=True)
        fake_clock.advance(1.0)
        t.lap()
        t.stop()
    assert silent_logs.output == []

    with capture_logs(custom_logger, level=logging.INFO) as end_only_logs:
        t = Timer("EndOnly", logger=custom_logger, log_start=False)
        fake_clock.advance(1.0)
        t.stop()
    assert len(end_only_logs.output) == 1
    assert "EndOnly took 1.00 seconds to complete" in end_only_logs.output[0]


def test_default_name_repr_and_str(fake_clock):
    t = Timer(autostart=False, silent=True)
    assert t.name == "Timer"
    assert "status='idle'" in repr(t)
    assert str(t) == "Timer: 0.00 µs (idle)"

    t.start()
    fake_clock.advance(1.5)
    assert "status='running'" in repr(t)
    assert str(t) == "Timer: 1.50 seconds (running)"

    t.pause()
    assert "status='paused'" in repr(t)
    assert str(t) == "Timer: 1.50 seconds (paused)"

    t.stop()
    assert "status='stopped'" in repr(t)
    assert str(t) == "Timer: 1.50 seconds (stopped)"
