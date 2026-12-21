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
