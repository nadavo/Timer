# Simple Yet Convenient Timer (`syct`)

[![PyPI version](https://img.shields.io/pypi/v/syct.svg)](https://pypi.org/project/syct/)
[![Python versions](https://img.shields.io/badge/python-%3E%3D3.6-blue.svg)](https://pypi.org/project/syct/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A lightweight, zero-dependency Python timer for measuring and logging execution time across functions, code blocks, and manual checkpoints — with full sync/async support, laps, pause/resume, and automatic human-readable duration formatting (`µs`, `ms`, `seconds`, `minutes`, `hours`, `days`).

## Installation

```bash
pip install syct
```

## Quick Start

### 1. Function Decorator (`@timer`)

Works with both synchronous and asynchronous functions:

```python
import asyncio
import logging
from time import sleep
from syct import timer

@timer
def my_task():
    sleep(2)

@timer("Custom Task Name", log_level=logging.DEBUG, precision=3)
def another_task():
    sleep(1)

@timer
async def async_task():
    await asyncio.sleep(2)
```

Calling `my_task()` logs:

```text
INFO - 12:34:56 - Started Timer for my_task
INFO - 12:34:58 - my_task took 2.00 seconds to complete
```

If a decorated function raises an exception, the timer still stops and logs the elapsed duration before propagating the exception.

### 2. Context Manager (`with Timer` / `async with Timer`)

```python
import asyncio
from time import sleep
from syct import Timer

with Timer("Sync block") as t:
    sleep(1)
    sleep(1)

print(f"Elapsed: {t.elapsed:.2f}s")

async def run():
    async with Timer("Async block") as t:
        await asyncio.sleep(1.5)
    print(f"Async elapsed: {t.elapsed:.2f}s")
```

Output:

```text
INFO - 12:34:56 - Started Timer for Sync block
INFO - 12:34:58 - Sync block took 2.00 seconds to complete
Elapsed: 2.00s
```

A `Timer` instance can also be reused across multiple `with` / `async with` blocks — re-entering a stopped timer automatically resets and restarts it.

### 3. Manual Lifecycle Controls (`start`, `lap`, `pause`, `resume`, `stop`, `reset`, `restart`)

```python
from time import sleep
from syct import Timer

t = Timer("ETL Pipeline", autostart=False)
t.start()

sleep(1)
t.lap("extract")

t.pause()
sleep(0.5)  # paused time is excluded from elapsed duration
t.resume()

sleep(1)
t.lap("transform")

elapsed = t.stop()  # idempotent; returns elapsed seconds as a float
print(t.laps)       # list of individual lap durations in seconds
print(t)            # ETL Pipeline: 2.00 seconds (stopped)

t.restart()         # reset and start again
```

Live state properties are available at any time:
- `t.elapsed` (`float`): live elapsed seconds while running, frozen when paused or stopped.
- `t.running` (`bool`): `True` while actively measuring.
- `t.paused` (`bool`): `True` while paused.
- `t.laps` (`list[float]`): recorded lap durations.

### 4. Standalone Duration Formatting

```python
from syct import Timer

Timer.format_duration(0.00042)             # "420.00 µs"
Timer.format_duration(0.0125)              # "12.50 ms"
Timer.format_duration(90.5)                # "1 minute and 30.50 seconds"
Timer.format_duration(5400)                # "1 hour and 30.00 minutes"
Timer.format_duration(90060)               # "1 day, 1 hour, and 1.00 minutes"
Timer.format_duration(1.23456, precision=3) # "1.235 seconds"
```

## Options

Both `Timer(...)` and `@timer(...)` accept:

| Option | Default | Description |
| --- | --- | --- |
| `name` | `"Timer"` / function name | Label included in log messages and `str(t)`. Can be passed positionally to `@timer("Label")`. |
| `log_level` | `logging.INFO` | Logging level used for timer messages. |
| `logger` | `None` | Custom `logging.Logger` instance (left completely unmodified by `syct`). |
| `autostart` | `True` | Start immediately on construction (`Timer` only). |
| `silent` | `False` | Disable all logging when using `t.elapsed` / `t.stop()` programmatically. |
| `log_start` | `True` | Suppress only the `"Started Timer..."` log message when `False`. |
| `precision` | `2` | Decimal places for formatted durations (must be `>= 0`). |
| `time_format` | `"%H:%M:%S"` | `strftime` format for timestamps on the default logger. |

### Logging Behavior

When no custom `logger` is provided, `syct` uses a single shared `"syct"` logger with `propagate = False`. This avoids leaking per-timer loggers into `logging`'s global registry, prevents duplicate log lines when a root logger is configured, and ensures `DEBUG` timers aren't silenced by later `WARNING` timers.

## Development & Testing

```bash
pip install -e ".[dev]"
pytest -v
```

## License

MIT — see [LICENSE](LICENSE).
