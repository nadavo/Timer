import functools
import inspect
import logging
from time import localtime, strftime
from timeit import default_timer
from typing import Any, Callable, List, Optional, Union


class Timer:
    """
    Simple (Yet Convenient) Timer class which measures and logs elapsed runtime
    for any arbitrary piece of code.
    """

    DEFAULT_TIME_FORMAT = "%H:%M:%S"
    DEFAULT_LOGGER_NAME = "syct"

    def __init__(
        self,
        name: str = "Timer",
        log_level: int = logging.INFO,
        logger: Optional[logging.Logger] = None,
        *,
        autostart: bool = True,
        silent: bool = False,
        log_start: bool = True,
        precision: int = 2,
        time_format: str = DEFAULT_TIME_FORMAT,
    ):
        if precision < 0:
            raise ValueError("precision must be non-negative")

        self.name = name
        self.log_level = logging.INFO if log_level is None else log_level
        self.silent = silent
        self.log_start = log_start
        self.precision = precision
        self.time_format = time_format
        self.logger = self.init_logger(
            logger=logger,
            level=self.log_level,
            name=self.DEFAULT_LOGGER_NAME,
            time_format=self.time_format,
        )

        self._start_time: Optional[float] = None
        self._end_time: Optional[float] = None
        self._accumulated: float = 0.0
        self._running: bool = False
        self._paused: bool = False
        self._stopped: bool = False
        self._last_lap_elapsed: float = 0.0
        self.laps: List[float] = []

        if autostart:
            self.start()

    @property
    def running(self) -> bool:
        """Whether the timer is currently running."""
        return self._running

    @property
    def paused(self) -> bool:
        """Whether the timer is currently paused."""
        return self._paused

    @property
    def elapsed(self) -> float:
        """Elapsed time in seconds (live while running, frozen when paused or stopped)."""
        if self._running and self._start_time is not None:
            return self._accumulated + (default_timer() - self._start_time)
        return self._accumulated

    @property
    def _status(self) -> str:
        if self._running:
            return "running"
        if self._paused:
            return "paused"
        if self._stopped:
            return "stopped"
        return "idle"

    def __repr__(self) -> str:
        return (
            f"Timer(name={self.name!r}, status={self._status!r}, "
            f"elapsed={self.elapsed:.6f})"
        )

    def __str__(self) -> str:
        return f"{self.name}: {self.format_duration(self.elapsed, self.precision)} ({self._status})"

    def __enter__(self) -> "Timer":
        if self._stopped:
            self.restart()
        elif not self._running and not self._paused:
            self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._running or self._paused:
            self.stop()

    async def __aenter__(self) -> "Timer":
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        self.__exit__(exc_type, exc_val, exc_tb)

    def start(self) -> "Timer":
        """Start the timer. If previously stopped, resets accumulated time first."""
        if self._running:
            raise RuntimeError("Timer is already running")
        if self._paused:
            raise RuntimeError(
                "Timer is paused; call resume() to continue or restart() to start over"
            )
        if self._stopped:
            self.reset()

        if not self.silent and self.log_start:
            self.logger.log(
                level=self.log_level, msg=f"Started Timer for {self.name}"
            )
        self._start_time = default_timer()
        self._running = True
        return self

    def pause(self) -> float:
        """Pause a running timer and return the elapsed time accumulated so far."""
        if not self._running or self._start_time is None:
            raise RuntimeError("Cannot pause a timer that is not running")
        now = default_timer()
        self._accumulated += now - self._start_time
        self._start_time = None
        self._running = False
        self._paused = True
        return self._accumulated

    def resume(self) -> "Timer":
        """Resume a paused timer."""
        if not self._paused:
            raise RuntimeError("Cannot resume a timer that is not paused")
        self._start_time = default_timer()
        self._running = True
        self._paused = False
        return self

    def lap(self, label: Optional[str] = None) -> float:
        """Record and optionally log the duration since the previous lap (or start)."""
        if not self._running and not self._paused:
            raise RuntimeError("Cannot record a lap on a timer that is not running")
        total = self.elapsed
        lap_duration = total - self._last_lap_elapsed
        self._last_lap_elapsed = total
        self.laps.append(lap_duration)
        if not self.silent:
            lap_tag = (
                f"lap {len(self.laps)}: {label}" if label else f"lap {len(self.laps)}"
            )
            self.logger.log(
                level=self.log_level,
                msg=(
                    f"{self.name} [{lap_tag}] took "
                    f"{self.format_duration(lap_duration, self.precision)} "
                    f"(total: {self.format_duration(total, self.precision)})"
                ),
            )
        return lap_duration

    def stop(self) -> float:
        """
        Stop the timer, log the elapsed duration (unless silent), and return elapsed seconds.
        Calling stop() on an already-stopped timer is a no-op and returns the recorded elapsed time.
        """
        if self._stopped:
            return self._accumulated
        if not self._running and not self._paused:
            raise RuntimeError("Timer has not been started")

        now = default_timer()
        if self._running and self._start_time is not None:
            self._accumulated += now - self._start_time
        self._start_time = None
        self._end_time = now
        self._running = False
        self._paused = False
        self._stopped = True

        if not self.silent:
            self.logger.log(level=self.log_level, msg=self._format_elapsed_msg())
        return self._accumulated

    def reset(self) -> "Timer":
        """Reset the timer back to its initial idle state."""
        self._start_time = None
        self._end_time = None
        self._accumulated = 0.0
        self._running = False
        self._paused = False
        self._stopped = False
        self._last_lap_elapsed = 0.0
        self.laps.clear()
        return self

    def restart(self) -> "Timer":
        """Reset and immediately start the timer."""
        return self.reset().start()

    @staticmethod
    def format_duration(elapsed: float, precision: int = 2) -> str:
        """Format a duration in seconds into a human-readable string."""
        if precision < 0:
            raise ValueError("precision must be non-negative")
        elapsed = max(0.0, elapsed)

        if elapsed < 0.001:
            us = round(elapsed * 1_000_000.0, precision)
            if us < 1000.0:
                return f"{us:.{precision}f} µs"

        if elapsed < 0.1:
            ms = round(elapsed * 1000.0, precision)
            if ms < 100.0:
                return f"{ms:.{precision}f} ms"

        if elapsed < 60.0:
            secs = round(elapsed, precision)
            if secs < 60.0:
                sec_unit = "second" if (precision == 0 and secs == 1) else "seconds"
                return f"{secs:.{precision}f} {sec_unit}"

        if elapsed < 3600.0:
            total_minutes, rem_secs = divmod(elapsed, 60.0)
            minutes = int(total_minutes)
            secs = round(rem_secs, precision)
            if secs >= 60.0:
                minutes += 1
                secs = 0.0
            if minutes < 60:
                min_unit = "minute" if minutes == 1 else "minutes"
                sec_unit = "second" if (precision == 0 and secs == 1) else "seconds"
                return f"{minutes} {min_unit} and {secs:.{precision}f} {sec_unit}"

        if elapsed < 86400.0:
            total_hours, rem_secs = divmod(elapsed, 3600.0)
            hours = int(total_hours)
            mins = round(rem_secs / 60.0, precision)
            if mins >= 60.0:
                hours += 1
                mins = 0.0
            if hours < 24:
                hr_unit = "hour" if hours == 1 else "hours"
                min_unit = "minute" if (precision == 0 and mins == 1) else "minutes"
                return f"{hours} {hr_unit} and {mins:.{precision}f} {min_unit}"

        total_days, rem_secs = divmod(elapsed, 86400.0)
        days = int(total_days)
        total_hours, rem_secs = divmod(rem_secs, 3600.0)
        hours = int(total_hours)
        mins = round(rem_secs / 60.0, precision)
        if mins >= 60.0:
            hours += 1
            mins = 0.0
        if hours >= 24:
            days += 1
            hours = 0
        day_unit = "day" if days == 1 else "days"
        hr_unit = "hour" if hours == 1 else "hours"
        min_unit = "minute" if (precision == 0 and mins == 1) else "minutes"
        return f"{days} {day_unit}, {hours} {hr_unit}, and {mins:.{precision}f} {min_unit}"

    def _format_elapsed_msg(self) -> str:
        """Format the completion log message according to elapsed time units."""
        return (
            f"{self.name} took "
            f"{self.format_duration(self.elapsed, self.precision)} to complete"
        )

    @staticmethod
    def init_logger(
        logger: Optional[logging.Logger] = None,
        level: int = logging.INFO,
        name: str = DEFAULT_LOGGER_NAME,
        time_format: str = DEFAULT_TIME_FORMAT,
    ) -> logging.Logger:
        if logger is not None:
            return logger

        resolved_logger = logging.getLogger(name)
        if resolved_logger.level == logging.NOTSET or level < resolved_logger.level:
            resolved_logger.setLevel(level)

        formatter = logging.Formatter(
            "{levelname} - {asctime} - {message}",
            datefmt=time_format,
            style="{",
        )
        if not resolved_logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(formatter)
            setattr(handler, "_syct_default", True)
            resolved_logger.addHandler(handler)
            resolved_logger.propagate = False
        else:
            for handler in resolved_logger.handlers:
                if getattr(handler, "_syct_default", False):
                    handler.setFormatter(formatter)
        return resolved_logger

    @staticmethod
    def get_default_timestamp(time_format: str = DEFAULT_TIME_FORMAT) -> str:
        return f"{strftime(time_format, localtime())} -"


def timer(
    _func: Union[Callable[..., Any], str, None] = None,
    *,
    name: Optional[str] = None,
    logger: Optional[logging.Logger] = None,
    log_level: Optional[int] = logging.INFO,
    silent: bool = False,
    log_start: bool = True,
    precision: int = 2,
    time_format: str = Timer.DEFAULT_TIME_FORMAT,
):
    """
    Timer decorator which utilizes a Timer object for timing a synchronous
    or asynchronous function's runtime.
    """
    if isinstance(_func, str):
        if name is not None:
            raise TypeError(
                "Cannot specify timer name both positionally and as a keyword argument"
            )
        name = _func
        _func = None
    elif _func is not None and not callable(_func):
        raise TypeError(
            f"@timer expected a callable or a name string, got {type(_func).__name__}"
        )

    resolved_level = logging.INFO if log_level is None else log_level

    def timer_decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        timer_name = getattr(func, "__name__", repr(func)) if name is None else name
        is_async = inspect.iscoroutinefunction(func) or inspect.iscoroutinefunction(
            getattr(func, "__call__", None)
        )

        if is_async:

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                async with Timer(
                    name=timer_name,
                    logger=logger,
                    log_level=resolved_level,
                    silent=silent,
                    log_start=log_start,
                    precision=precision,
                    time_format=time_format,
                ):
                    return await func(*args, **kwargs)

            return async_wrapper

        @functools.wraps(func)
        def wrapper_timer(*args: Any, **kwargs: Any) -> Any:
            with Timer(
                name=timer_name,
                logger=logger,
                log_level=resolved_level,
                silent=silent,
                log_start=log_start,
                precision=precision,
                time_format=time_format,
            ):
                return func(*args, **kwargs)

        return wrapper_timer

    if _func is None:
        return timer_decorator
    return timer_decorator(_func)
