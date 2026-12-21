import asyncio
import logging
import unittest
from unittest.mock import patch

from syct import Timer, timer


class FakeClock:
    """Deterministic monotonic clock for patching syct.timer_module.default_timer."""

    def __init__(self, start: float = 1000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class TestFormatDuration(unittest.TestCase):
    def test_zero_and_negative_clamped(self):
        self.assertEqual(Timer.format_duration(0.0), "0.00 µs")
        self.assertEqual(Timer.format_duration(-1.5), "0.00 µs")

    def test_microseconds_and_boundary(self):
        self.assertEqual(Timer.format_duration(0.0005), "500.00 µs")
        self.assertEqual(Timer.format_duration(0.0009999), "999.90 µs")
        self.assertEqual(Timer.format_duration(0.000999999), "1.00 ms")

    def test_milliseconds_and_boundary(self):
        self.assertEqual(Timer.format_duration(0.002), "2.00 ms")
        self.assertEqual(Timer.format_duration(0.05), "50.00 ms")
        self.assertEqual(Timer.format_duration(0.09999), "99.99 ms")
        self.assertEqual(Timer.format_duration(0.099999), "0.10 seconds")

    def test_seconds_and_boundary(self):
        self.assertEqual(Timer.format_duration(5.0), "5.00 seconds")
        self.assertEqual(Timer.format_duration(1.0, precision=0), "1 second")
        self.assertEqual(Timer.format_duration(2.0, precision=0), "2 seconds")
        self.assertEqual(Timer.format_duration(59.999), "1 minute and 0.00 seconds")

    def test_minutes_and_boundaries(self):
        self.assertEqual(Timer.format_duration(60.0), "1 minute and 0.00 seconds")
        self.assertEqual(Timer.format_duration(90.5), "1 minute and 30.50 seconds")
        self.assertEqual(Timer.format_duration(125.25), "2 minutes and 5.25 seconds")
        self.assertEqual(Timer.format_duration(119.999), "2 minutes and 0.00 seconds")
        self.assertEqual(Timer.format_duration(3599.999), "1 hour and 0.00 minutes")

    def test_hours_and_boundary(self):
        # Regression test for the old `hours % 60.0` bug (5400s used to print 1.50 minutes)
        self.assertEqual(Timer.format_duration(3600.0), "1 hour and 0.00 minutes")
        self.assertEqual(Timer.format_duration(5400.0), "1 hour and 30.00 minutes")
        self.assertEqual(Timer.format_duration(7200.0), "2 hours and 0.00 minutes")
        self.assertEqual(Timer.format_duration(3600.0 * 3 + 60.0 * 15.5), "3 hours and 15.50 minutes")
        self.assertEqual(
            Timer.format_duration(86399.9),
            "1 day, 0 hours, and 0.00 minutes",
        )

    def test_days(self):
        self.assertEqual(
            Timer.format_duration(86400.0),
            "1 day, 0 hours, and 0.00 minutes",
        )
        self.assertEqual(
            Timer.format_duration(86400.0 * 2 + 3600.0 * 3 + 60.0 * 30),
            "2 days, 3 hours, and 30.00 minutes",
        )

    def test_custom_precision_and_validation(self):
        self.assertEqual(Timer.format_duration(1.23456, precision=3), "1.235 seconds")
        self.assertEqual(Timer.format_duration(0.00234, precision=4), "2.3400 ms")
        with self.assertRaises(ValueError):
            Timer.format_duration(1.0, precision=-1)
        with self.assertRaises(ValueError):
            Timer("bad", precision=-1)


class TestTimerLifecycle(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.patcher = patch("syct.timer_module.default_timer", self.clock)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()

    def test_autostart_live_elapsed_and_stop(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            t = Timer("Job")
            self.assertTrue(t.running)
            self.assertFalse(t.paused)
            self.clock.advance(1.25)
            self.assertAlmostEqual(t.elapsed, 1.25)
            self.clock.advance(0.75)
            returned = t.stop()

        self.assertFalse(t.running)
        self.assertAlmostEqual(returned, 2.0)
        self.assertAlmostEqual(t.elapsed, 2.0)
        self.clock.advance(10.0)
        self.assertAlmostEqual(t.elapsed, 2.0)
        self.assertEqual(
            logs.output,
            [
                "INFO:syct:Started Timer for Job",
                "INFO:syct:Job took 2.00 seconds to complete",
            ],
        )

    def test_double_stop_is_idempotent(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            t = Timer("Once")
            self.clock.advance(3.0)
            first = t.stop()
            end_time = t._end_time
            self.clock.advance(5.0)
            second = t.stop()

        self.assertAlmostEqual(first, 3.0)
        self.assertAlmostEqual(second, 3.0)
        self.assertEqual(t._end_time, end_time)
        self.assertEqual(len(logs.output), 2)

    def test_autostart_false_and_invalid_transitions(self):
        t = Timer("Lazy", autostart=False, silent=True)
        self.assertFalse(t.running)
        self.assertFalse(t.paused)
        self.assertEqual(t.elapsed, 0.0)

        with self.assertRaises(RuntimeError):
            t.stop()
        with self.assertRaises(RuntimeError):
            t.pause()
        with self.assertRaises(RuntimeError):
            t.resume()
        with self.assertRaises(RuntimeError):
            t.lap()

        t.start()
        with self.assertRaises(RuntimeError):
            t.start()
        self.clock.advance(1.5)
        self.assertAlmostEqual(t.stop(), 1.5)

    def test_pause_resume_and_stop_while_paused(self):
        t = Timer("Pausable", silent=True)
        self.clock.advance(2.0)
        paused_at = t.pause()
        self.assertAlmostEqual(paused_at, 2.0)
        self.assertTrue(t.paused)
        self.assertFalse(t.running)

        with self.assertRaises(RuntimeError):
            t.pause()
        with self.assertRaises(RuntimeError):
            t.start()

        self.clock.advance(10.0)  # excluded while paused
        self.assertAlmostEqual(t.elapsed, 2.0)

        t.resume()
        self.assertTrue(t.running)
        self.assertFalse(t.paused)
        self.clock.advance(3.0)
        t.pause()
        self.clock.advance(5.0)  # excluded while paused
        final = t.stop()
        self.assertAlmostEqual(final, 5.0)
        self.assertFalse(t.paused)
        self.assertFalse(t.running)

    def test_lap_recording_and_logging(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            t = Timer("Pipeline")
            self.clock.advance(1.0)
            lap1 = t.lap("load")
            self.clock.advance(2.5)
            lap2 = t.lap()
            self.clock.advance(0.5)
            total = t.stop()

        self.assertAlmostEqual(lap1, 1.0)
        self.assertAlmostEqual(lap2, 2.5)
        self.assertEqual(t.laps, [1.0, 2.5])
        self.assertAlmostEqual(total, 4.0)
        self.assertEqual(
            logs.output,
            [
                "INFO:syct:Started Timer for Pipeline",
                "INFO:syct:Pipeline [lap 1: load] took 1.00 seconds (total: 1.00 seconds)",
                "INFO:syct:Pipeline [lap 2] took 2.50 seconds (total: 3.50 seconds)",
                "INFO:syct:Pipeline took 4.00 seconds to complete",
            ],
        )

    def test_reset_and_restart(self):
        t = Timer("Reusable", silent=True)
        self.clock.advance(2.0)
        t.lap()
        t.stop()

        t.reset()
        self.assertFalse(t.running)
        self.assertEqual(t.elapsed, 0.0)
        self.assertEqual(t.laps, [])

        t.restart()
        self.assertTrue(t.running)
        self.clock.advance(0.5)
        self.assertAlmostEqual(t.stop(), 0.5)

    def test_silent_and_log_start_false(self):
        custom_logger = logging.getLogger("test.silent_flags")
        custom_logger.setLevel(logging.DEBUG)

        with self.assertNoLogs(custom_logger, level="DEBUG"):
            t = Timer("Quiet", logger=custom_logger, silent=True)
            self.clock.advance(1.0)
            t.lap()
            t.stop()

        with self.assertLogs(custom_logger, level="INFO") as logs:
            t = Timer("EndOnly", logger=custom_logger, log_start=False)
            self.clock.advance(1.0)
            t.stop()
        self.assertEqual(len(logs.output), 1)
        self.assertIn("EndOnly took 1.00 seconds to complete", logs.output[0])

    def test_default_name_repr_and_str(self):
        t = Timer(autostart=False, silent=True)
        self.assertEqual(t.name, "Timer")
        self.assertIn("status='idle'", repr(t))
        self.assertEqual(str(t), "Timer: 0.00 µs (idle)")

        t.start()
        self.clock.advance(1.5)
        self.assertIn("status='running'", repr(t))
        self.assertEqual(str(t), "Timer: 1.50 seconds (running)")

        t.pause()
        self.assertIn("status='paused'", repr(t))
        self.assertEqual(str(t), "Timer: 1.50 seconds (paused)")

        t.stop()
        self.assertIn("status='stopped'", repr(t))
        self.assertEqual(str(t), "Timer: 1.50 seconds (stopped)")


class TestTimerContextManagers(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.patcher = patch("syct.timer_module.default_timer", self.clock)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()

    def test_with_block_logs_once_and_records_elapsed(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            with Timer("Block") as t:
                self.clock.advance(2.5)
        self.assertAlmostEqual(t.elapsed, 2.5)
        self.assertEqual(len(logs.output), 2)

    def test_manual_stop_inside_with_block_does_not_double_log(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            with Timer("EarlyStop") as t:
                self.clock.advance(1.0)
                t.stop()
                self.clock.advance(5.0)
        self.assertAlmostEqual(t.elapsed, 1.0)
        self.assertEqual(len(logs.output), 2)

    def test_with_block_logs_on_exception(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            with self.assertRaises(ValueError):
                with Timer("Exploding") as t:
                    self.clock.advance(1.25)
                    raise ValueError("boom")
        self.assertAlmostEqual(t.elapsed, 1.25)
        self.assertEqual(len(logs.output), 2)
        self.assertIn("Exploding took 1.25 seconds to complete", logs.output[1])

    def test_reusable_context_manager_resets_between_entries(self):
        t = Timer("Repeat", autostart=False, silent=True)
        with t:
            self.clock.advance(2.0)
        self.assertAlmostEqual(t.elapsed, 2.0)

        with t:
            self.clock.advance(0.5)
        self.assertAlmostEqual(t.elapsed, 0.5)

    def test_async_with_context_manager(self):
        async def run():
            with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
                async with Timer("AsyncBlock") as t:
                    await asyncio.sleep(0)
                    self.clock.advance(3.25)
            return t, logs.output

        t, messages = asyncio.run(run())
        self.assertAlmostEqual(t.elapsed, 3.25)
        self.assertEqual(
            messages,
            [
                "INFO:syct:Started Timer for AsyncBlock",
                "INFO:syct:AsyncBlock took 3.25 seconds to complete",
            ],
        )


class TestTimerDecorator(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.patcher = patch("syct.timer_module.default_timer", self.clock)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()

    def test_bare_decorator_preserves_metadata_and_return_value(self):
        @timer
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            self.clock.advance(0.005)
            return a + b

        self.assertEqual(add.__name__, "add")
        self.assertEqual(add.__doc__, "Add two numbers.")

        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            result = add(2, 3)

        self.assertEqual(result, 5)
        self.assertEqual(
            logs.output,
            [
                "INFO:syct:Started Timer for add",
                "INFO:syct:add took 5.00 ms to complete",
            ],
        )

    def test_empty_parens_and_positional_name(self):
        @timer()
        def empty_parens():
            self.clock.advance(1.0)
            return "ok"

        @timer("Custom Label", log_level=logging.DEBUG)
        def pos_name():
            self.clock.advance(2.0)
            return 42

        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="DEBUG") as logs:
            self.assertEqual(empty_parens(), "ok")
            self.assertEqual(pos_name(), 42)

        self.assertEqual(
            logs.output,
            [
                "INFO:syct:Started Timer for empty_parens",
                "INFO:syct:empty_parens took 1.00 seconds to complete",
                "DEBUG:syct:Started Timer for Custom Label",
                "DEBUG:syct:Custom Label took 2.00 seconds to complete",
            ],
        )

    def test_log_level_none_defaults_to_info(self):
        @timer(name="NullLevel", log_level=None)
        def fn():
            self.clock.advance(1.0)

        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            fn()
        self.assertIn("INFO:syct:NullLevel took 1.00 seconds to complete", logs.output)

    def test_invalid_decorator_arguments(self):
        with self.assertRaises(TypeError):
            timer("a", name="b")
        with self.assertRaises(TypeError):
            timer(123)  # type: ignore[arg-type]

    def test_sync_decorator_logs_when_exception_raised(self):
        @timer("FailingFn")
        def fail():
            self.clock.advance(1.5)
            raise KeyError("missing")

        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
            with self.assertRaises(KeyError):
                fail()

        self.assertEqual(
            logs.output,
            [
                "INFO:syct:Started Timer for FailingFn",
                "INFO:syct:FailingFn took 1.50 seconds to complete",
            ],
        )

    def test_async_decorator_measures_awaited_execution_and_exceptions(self):
        @timer("AsyncTask")
        async def fetch(x: int) -> int:
            await asyncio.sleep(0)
            self.clock.advance(4.5)
            return x * 2

        @timer("FailingAsync")
        async def fail_async():
            await asyncio.sleep(0)
            self.clock.advance(0.25)
            raise RuntimeError("async boom")

        async def run():
            with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="INFO") as logs:
                val = await fetch(21)
                with self.assertRaises(RuntimeError):
                    await fail_async()
            return val, logs.output

        val, messages = asyncio.run(run())
        self.assertEqual(val, 42)
        self.assertEqual(
            messages,
            [
                "INFO:syct:Started Timer for AsyncTask",
                "INFO:syct:AsyncTask took 4.50 seconds to complete",
                "INFO:syct:Started Timer for FailingAsync",
                "INFO:syct:FailingAsync took 0.25 seconds to complete",
            ],
        )


class TestLoggingAndTimestamp(unittest.TestCase):
    def test_no_logger_registry_leak_for_dynamic_names(self):
        before = set(logging.Logger.manager.loggerDict.keys())
        for i in range(50):
            t = Timer(f"dynamic-ephemeral-timer-{i}", silent=True)
            t.stop()
        after = set(logging.Logger.manager.loggerDict.keys())
        new_loggers = after - before
        self.assertTrue(new_loggers <= {Timer.DEFAULT_LOGGER_NAME})

    def test_no_duplicate_logs_and_not_suppressed_by_root_logger(self):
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
            with patch("sys.stderr") as mock_stderr:
                t = Timer("Isolated", log_level=logging.INFO)
                # Even with a root WARNING handler present, syct attaches its own handler
                # and does not propagate duplicate records to root.
                self.assertEqual(len(syct_logger.handlers), 1)
                self.assertFalse(syct_logger.propagate)
                t.stop()
                self.assertEqual(root_records, [])
                written = "".join(call.args[0] for call in mock_stderr.write.call_args_list)
                self.assertIn("Started Timer for Isolated", written)
                self.assertIn("Isolated took", written)
        finally:
            root_logger.removeHandler(root_handler)
            root_logger.setLevel(orig_root_level)
            syct_logger.handlers[:] = orig_handlers
            syct_logger.propagate = orig_propagate
            syct_logger.setLevel(orig_level)

    def test_interleaved_debug_and_warning_timers_do_not_drop_debug(self):
        with self.assertLogs(Timer.DEFAULT_LOGGER_NAME, level="DEBUG") as logs:
            t_debug = Timer("DebugTimer", log_level=logging.DEBUG)
            t_warn = Timer("WarnTimer", log_level=logging.WARNING)
            t_warn.stop()
            t_debug.stop()

        joined = "\n".join(logs.output)
        self.assertIn("DEBUG:syct:Started Timer for DebugTimer", joined)
        self.assertIn("DEBUG:syct:DebugTimer took", joined)
        self.assertIn("WARNING:syct:Started Timer for WarnTimer", joined)
        self.assertIn("WARNING:syct:WarnTimer took", joined)

    def test_custom_logger_is_not_mutated(self):
        custom = logging.getLogger("test.custom_unmodified")
        custom.setLevel(logging.ERROR)
        orig_handlers = list(custom.handlers)

        t = Timer("CustomLoggerTimer", logger=custom, log_level=logging.INFO)
        t.stop()

        self.assertEqual(custom.level, logging.ERROR)
        self.assertEqual(custom.handlers, orig_handlers)

    def test_get_default_timestamp_uses_wall_clock(self):
        with patch("syct.timer_module.localtime") as mock_localtime:
            import time

            mock_localtime.return_value = time.struct_time(
                (2026, 12, 21, 14, 30, 45, 0, 355, 0)
            )
            ts = Timer.get_default_timestamp()
        mock_localtime.assert_called_once_with()
        self.assertEqual(ts, "14:30:45 -")


if __name__ == "__main__":
    unittest.main()
