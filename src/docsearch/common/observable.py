"""A tiny observer list with no framework dependency (M5-T01).

View models use it to tell views that their state changed. It is generic: any layer may use it.
Callbacks run synchronously in the order they subscribed. ``subscribe`` returns a function that
removes the callback again.
"""

from __future__ import annotations

from collections.abc import Callable


class Observable[T]:
    """A list of callbacks that each receive the same value when :meth:`notify` is called."""

    def __init__(self) -> None:
        self._callbacks: list[Callable[[T], None]] = []

    def subscribe(self, callback: Callable[[T], None]) -> Callable[[], None]:
        """Add ``callback``; return a function that removes it again."""
        self._callbacks.append(callback)

        def unsubscribe() -> None:
            if callback in self._callbacks:
                self._callbacks.remove(callback)

        return unsubscribe

    def notify(self, value: T) -> None:
        """Call every subscriber with ``value``."""
        for callback in tuple(self._callbacks):
            callback(value)
