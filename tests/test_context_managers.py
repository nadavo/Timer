import asyncio
import logging

import pytest

from syct import Timer


def test_with_block_logs_once_and_records_elapsed(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        with Timer("Block") as t:
            fake_clock.advance(2.5)
    assert t.elapsed == pytest.approx(2.5)
    assert len(logs.output) == 2


def test_manual_stop_inside_with_block_does_not_double_log(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        with Timer("EarlyStop") as t:
            fake_clock.advance(1.0)
            t.stop()
            fake_clock.advance(5.0)
    assert t.elapsed == pytest.approx(1.0)
    assert len(logs.output) == 2


def test_with_block_logs_on_exception(fake_clock, capture_logs):
    with capture_logs(level=logging.INFO) as logs:
        with pytest.raises(ValueError, match="boom"):
            with Timer("Exploding") as t:
                fake_clock.advance(1.25)
                raise ValueError("boom")
    assert t.elapsed == pytest.approx(1.25)
    assert len(logs.output) == 2
    assert "Exploding took 1.25 seconds to complete" in logs.output[1]


def test_reusable_context_manager_resets_between_entries(fake_clock):
    t = Timer("Repeat", autostart=False, silent=True)
    with t:
        fake_clock.advance(2.0)
    assert t.elapsed == pytest.approx(2.0)

    with t:
        fake_clock.advance(0.5)
    assert t.elapsed == pytest.approx(0.5)


def test_async_with_context_manager(fake_clock, capture_logs):
    async def run():
        with capture_logs(level=logging.INFO) as logs:
            async with Timer("AsyncBlock") as t:
                await asyncio.sleep(0)
                fake_clock.advance(3.25)
        return t, logs.output

    t, messages = asyncio.run(run())
    assert t.elapsed == pytest.approx(3.25)
    assert messages == [
        "INFO:syct:Started Timer for AsyncBlock",
        "INFO:syct:AsyncBlock took 3.25 seconds to complete",
    ]
