import asyncio
import logging

import pytest

from syct import timer


def test_bare_decorator_preserves_metadata_and_return_value(fake_clock, capture_logs):
    @timer
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        fake_clock.advance(0.005)
        return a + b

    assert add.__name__ == "add"
    assert add.__doc__ == "Add two numbers."

    with capture_logs(level=logging.INFO) as logs:
        result = add(2, 3)

    assert result == 5
    assert logs.output == [
        "INFO:syct:Started Timer for add",
        "INFO:syct:add took 5.00 ms to complete",
    ]


def test_empty_parens_and_positional_name(fake_clock, capture_logs):
    @timer()
    def empty_parens():
        fake_clock.advance(1.0)
        return "ok"

    @timer("Custom Label", log_level=logging.DEBUG)
    def pos_name():
        fake_clock.advance(2.0)
        return 42

    with capture_logs(level=logging.DEBUG) as logs:
        assert empty_parens() == "ok"
        assert pos_name() == 42

    assert logs.output == [
        "INFO:syct:Started Timer for empty_parens",
        "INFO:syct:empty_parens took 1.00 seconds to complete",
        "DEBUG:syct:Started Timer for Custom Label",
        "DEBUG:syct:Custom Label took 2.00 seconds to complete",
    ]


def test_log_level_none_defaults_to_info(fake_clock, capture_logs):
    @timer(name="NullLevel", log_level=None)
    def fn():
        fake_clock.advance(1.0)

    with capture_logs(level=logging.INFO) as logs:
        fn()
    assert "INFO:syct:NullLevel took 1.00 seconds to complete" in logs.output


def test_invalid_decorator_arguments():
    with pytest.raises(TypeError):
        timer("a", name="b")
    with pytest.raises(TypeError):
        timer(123)  # type: ignore[arg-type]


def test_sync_decorator_logs_when_exception_raised(fake_clock, capture_logs):
    @timer("FailingFn")
    def fail():
        fake_clock.advance(1.5)
        raise KeyError("missing")

    with capture_logs(level=logging.INFO) as logs:
        with pytest.raises(KeyError):
            fail()

    assert logs.output == [
        "INFO:syct:Started Timer for FailingFn",
        "INFO:syct:FailingFn took 1.50 seconds to complete",
    ]


def test_async_decorator_measures_awaited_execution_and_exceptions(
    fake_clock, capture_logs
):
    @timer("AsyncTask")
    async def fetch(x: int) -> int:
        await asyncio.sleep(0)
        fake_clock.advance(4.5)
        return x * 2

    @timer("FailingAsync")
    async def fail_async():
        await asyncio.sleep(0)
        fake_clock.advance(0.25)
        raise RuntimeError("async boom")

    async def run():
        with capture_logs(level=logging.INFO) as logs:
            val = await fetch(21)
            with pytest.raises(RuntimeError, match="async boom"):
                await fail_async()
        return val, logs.output

    val, messages = asyncio.run(run())
    assert val == 42
    assert messages == [
        "INFO:syct:Started Timer for AsyncTask",
        "INFO:syct:AsyncTask took 4.50 seconds to complete",
        "INFO:syct:Started Timer for FailingAsync",
        "INFO:syct:FailingAsync took 0.25 seconds to complete",
    ]
