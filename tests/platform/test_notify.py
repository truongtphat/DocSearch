"""The notifier protocol and the silent stand-in (M5-T09). No pop-up is shown in these tests."""

from __future__ import annotations

from docsearch.platform.notify import Notifier, NullNotifier


class RecordingNotifier:
    """A notifier that keeps what it was asked to show."""

    def __init__(self) -> None:
        self.shown: list[tuple[str, str]] = []

    def notify(self, title: str, body: str) -> None:
        self.shown.append((title, body))


def test_null_notifier_satisfies_the_protocol_and_shows_nothing() -> None:
    notifier = NullNotifier()

    assert isinstance(notifier, Notifier)
    assert notifier.notify("DocSearch", "Update finished: 1 new, 0 changed, 0 deleted") is None


def test_recording_notifier_satisfies_the_protocol_and_keeps_title_and_body() -> None:
    notifier = RecordingNotifier()

    assert isinstance(notifier, Notifier)
    notifier.notify("DocSearch", "2 files could not be read.")

    assert notifier.shown == [("DocSearch", "2 files could not be read.")]


def test_an_object_without_notify_is_not_a_notifier() -> None:
    assert not isinstance(object(), Notifier)
