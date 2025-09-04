import functools
from typing import Callable, Any


def format_temperature(temp: float | int | None) -> str:
    """Format temperature value to a string with °C."""
    try:
        if temp is None:
            return "N/A"
        return f"{float(temp):.1f}°C"
    except Exception:
        return str(temp)


def get_weather_icon(icon_code: str) -> str:
    """Return a small unicode icon or icon-code fallback for a given icon code."""
    mapping = {
        '01d': '☀️',
        '01n': '🌙',
        '02d': '🌤️',
        '02n': '🌤️',
        '03d': '⛅',
        '03n': '⛅',
        '04d': '☁️',
        '09d': '🌧️',
        '10d': '🌦️',
        '11d': '⛈️',
        '13d': '❄️',
        '50d': '🌫️'
    }
    return mapping.get(icon_code, '🌡️')


def cache_data(ttl_seconds: int = 300) -> Callable:
    """A very small no-op cache decorator placeholder.

    This keeps the same function signature expected by the app but does not
    implement persistent caching. It's safe and avoids import errors. For a
    production app you can replace this with functools.lru_cache or disk cache.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return func(*args, **kwargs)

        return wrapper

    return decorator
