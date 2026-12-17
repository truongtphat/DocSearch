"""Start of pass 2: probe OCR once, record it, and re-queue pages failed only for that (M13-T17).

When the probe reports OCR unavailable (Tesseract or its language data missing), the reason code
is stored under ``OCR_UNAVAILABLE_KEY`` so the status can show it, and no page is burnt through
its attempts. When OCR is available the key is removed and the pages that failed with
``OcrUnavailableError`` go back to the queue by themselves (D-097). Only codes and class names
are logged; never a message or document text.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from docsearch.index.control import OCR_UNAVAILABLE_KEY, delete_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.requeue import requeue_ocr_unavailable
from docsearch.ocr.base import OcrSettings

log = logging.getLogger("docsearch.ocr")

Availability = Callable[[OcrSettings], str | None]


def prepare_ocr(
    conn: IndexConnection, settings: OcrSettings, availability: Availability | None
) -> str | None:
    """Probe OCR once; return the reason code while it cannot run, else ``None``.

    ``availability`` is None when OCR is always taken as available (tests, fakes). Unavailable:
    the code is stored and logged, nothing is re-queued. Available: the stored code is removed
    and the pages that failed because OCR was missing are queued again.
    """
    reason = None if availability is None else availability(settings)
    if reason is not None:
        write_control(conn, OCR_UNAVAILABLE_KEY, reason)
        log.warning("OCR not available: %s", reason)
        return reason
    delete_control(conn, OCR_UNAVAILABLE_KEY)
    requeued = requeue_ocr_unavailable(conn)
    if requeued > 0:
        log.info("OCR re-queued %d pages that failed while OCR was not available", requeued)
    return None
