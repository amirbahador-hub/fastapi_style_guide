"""Small helpers with no dependency on the domain."""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

T = TypeVar("T")


def async_lru_cache(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
    """`functools.lru_cache` for coroutines: caches the *result*, not the coroutine.

    A plain `lru_cache` around an async function caches the coroutine object,
    which can only be awaited once. This awaits it, then caches the value.
    """
    cache: dict[Any, T] = {}

    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> T:
        key = (args, tuple(sorted(kwargs.items())))
        if key not in cache:
            cache[key] = await func(*args, **kwargs)
        return cache[key]

    wrapper.cache_clear = cache.clear  # type: ignore[attr-defined]
    return wrapper
