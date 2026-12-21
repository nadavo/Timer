from typing import Optional
from time import localtime, strftime
from timeit import default_timer
import logging
import functools


class Timer:
    """
    Simple (Yet Convenient) Timer class which logs elapsed runtime for any arbitrary piece of code
    """

    DEFAULT_TIME_FORMAT = "%H:%M:%S"
    DEFAULT_LOGGER_NAME = "syct"

    def __init__(
        self,
        name: str,
        log_level: int = logging.INFO,
        logger: Optional[logging.Logger] = None,
        *,
        precision: int = 2,
        time_format: str = DEFAULT_TIME_FORMAT,
    ):
        if precision < 0:
            raise ValueError("precision must be non-negative")

        self.name = name
        self.log_level = logging.INFO if log_level is None else log_level
        self.precision = precision
        self.time_format = time_format
        self.logger = self.init_logger(
            logger=logger,
            level=self.log_level,
            name=self.DEFAULT_LOGGER_NAME,
            time_format=self.time_format,
        )
        self._start_time = self._start()
        self._end_time = None
        self.elapsed = None

    def __enter__(self):
        return self

    def __exit__(self, var_type, value, traceback):
        self.stop()

    def _start(self) -> float:
        self.logger.log(msg=f"Started Timer for {self.name}", level=self.log_level)
        return default_timer()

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

    def stop(self) -> None:
        self._end_time = default_timer()
        self.elapsed = self._end_time - self._start_time
        self.logger.log(msg=self._format_elapsed_msg(), level=self.log_level)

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
    _args=None,
    *,
    name: Optional[str] = None,
    logger: Optional[logging.Logger] = None,
    log_level: Optional[int] = logging.INFO,
):
    """
    Timer decorator which utilizes a Timer object for timing a given function's runtime
    """

    def timer_decorator(func):
        @functools.wraps(func)
        def wrapper_timer(*args, **kwargs):
            if name is None:
                timer_name = func.__name__
            else:
                timer_name = name
            timer_wrapper = Timer(name=timer_name, logger=logger, log_level=log_level)
            func_ret_val = func(*args, **kwargs)
            timer_wrapper.stop()
            return func_ret_val

        return wrapper_timer

    if _args is None:
        return timer_decorator
    else:
        return timer_decorator(_args)
