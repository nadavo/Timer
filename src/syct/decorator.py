import functools
import inspect
import logging
from typing import Any, Callable, Optional, Union

from .core import Timer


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
