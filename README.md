# Simple Yet Convenient Timer (`syct`) for Python 3

### Installation
```bash
pip install syct
```

### Common Usage

#### Wrap a function (sync or async) with the `@timer` decorator
```python
from time import sleep
from syct import timer

@timer
def my_task():
    sleep(5)

@timer("Custom Task Name", log_level=logging.DEBUG, precision=3)
def another_task():
    sleep(1)

@timer
async def async_task():
    await asyncio.sleep(2)
```
Calling `my_task()` produces output like:
```text
INFO - 12:34:56 - Started Timer for my_task
INFO - 12:35:01 - my_task took 5.00 seconds to complete
```
If the decorated function raises an exception, the timer still stops and logs the elapsed duration before propagating the exception.

#### Wrap a block of code using `with Timer` or `async with Timer`
```python
from time import sleep
from syct import Timer

with Timer("with Timer block") as t:
    sleep(1)
    sleep(1)

print(f"Elapsed: {t.elapsed:.2f}s")
```
Produces output like:
```text
INFO - 12:34:56 - Started Timer for with Timer block
INFO - 12:34:58 - with Timer block took 2.00 seconds to complete
Elapsed: 2.00s
```

#### Create and control a `Timer` object manually
```python
from time import sleep
from syct import Timer

t = Timer("Manual Task", autostart=False)
t.start()
sleep(1)
t.lap("phase 1")
t.pause()
sleep(0.5)  # paused time is excluded
t.resume()
sleep(1)
elapsed = t.stop()  # returns elapsed seconds as a float
```

#### Additional Options
`Timer(...)` and `@timer(...)` support:
- `name`: label for the timer (defaults to `"Timer"`, or the decorated function's name).
- `log_level`: logging level (default `logging.INFO`).
- `logger`: custom `logging.Logger` instance (left unmodified by `syct`).
- `autostart`: start immediately on construction (`Timer` only, default `True`).
- `silent`: disable all logging when you only want `t.elapsed` / `t.stop()` programmatically (default `False`).
- `log_start`: suppress only the `"Started Timer..."` message when `False` (default `True`).
- `precision`: decimal places for formatted durations (default `2`).
- `time_format`: timestamp format string for the default logger (default `"%H:%M:%S"`).

### Running Tests
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# or with pytest:
pytest
```
