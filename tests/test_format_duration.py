import pytest

from syct import Timer


@pytest.mark.parametrize(
    ("elapsed", "precision", "expected"),
    [
        # Zero and negative clamping
        (0.0, 2, "0.00 µs"),
        (-1.5, 2, "0.00 µs"),
        # Microseconds and boundary rollover
        (0.0005, 2, "500.00 µs"),
        (0.0009999, 2, "999.90 µs"),
        (0.000999999, 2, "1.00 ms"),
        # Milliseconds and boundary rollover
        (0.002, 2, "2.00 ms"),
        (0.05, 2, "50.00 ms"),
        (0.09999, 2, "99.99 ms"),
        (0.099999, 2, "0.10 seconds"),
        # Seconds and boundary rollover
        (5.0, 2, "5.00 seconds"),
        (1.0, 0, "1 second"),
        (2.0, 0, "2 seconds"),
        (59.999, 2, "1 minute and 0.00 seconds"),
        # Minutes and boundaries
        (60.0, 2, "1 minute and 0.00 seconds"),
        (90.5, 2, "1 minute and 30.50 seconds"),
        (125.25, 2, "2 minutes and 5.25 seconds"),
        (119.999, 2, "2 minutes and 0.00 seconds"),
        (3599.999, 2, "1 hour and 0.00 minutes"),
        # Hours and boundary rollover (regression for old `hours % 60.0` bug)
        (3600.0, 2, "1 hour and 0.00 minutes"),
        (5400.0, 2, "1 hour and 30.00 minutes"),
        (7200.0, 2, "2 hours and 0.00 minutes"),
        (3600.0 * 3 + 60.0 * 15.5, 2, "3 hours and 15.50 minutes"),
        (86399.9, 2, "1 day, 0 hours, and 0.00 minutes"),
        # Days
        (86400.0, 2, "1 day, 0 hours, and 0.00 minutes"),
        (
            86400.0 * 2 + 3600.0 * 3 + 60.0 * 30,
            2,
            "2 days, 3 hours, and 30.00 minutes",
        ),
        # Custom precision
        (1.23456, 3, "1.235 seconds"),
        (0.00234, 4, "2.3400 ms"),
    ],
)
def test_format_duration(elapsed: float, precision: int, expected: str):
    assert Timer.format_duration(elapsed, precision=precision) == expected


def test_negative_precision_raises_value_error():
    with pytest.raises(ValueError, match="non-negative"):
        Timer.format_duration(1.0, precision=-1)
    with pytest.raises(ValueError, match="non-negative"):
        Timer("bad", precision=-1)
