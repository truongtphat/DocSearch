"""Re-queue a failed file so the next indexing pass reads it again (M5-T07).

Only the index is written here. The original file is never opened, so its bytes and its
modification time stay as they are. A file whose failure is an OCR failure gets its failed
OCR pages back in the queue; any other file gets its stored size and hash cleared, so the
next pass 1 sees it as changed and re-reads it.
"""

from __future__ import annotations

from docsearch.domain.enums import FailureReason, FileState
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork

RETRY_STAMP_SIZE = -1  # never equal to a real file size, so pass 1 cannot skip the file
REQUEUE_BATCH = 100


def requeue_file(conn: IndexConnection, file_id: int) -> None:
    """Remove the failure of ``file_id`` and queue it again for the next pass.

    OCR failures: the failed OCR jobs become pending and the file waits for OCR again.
    Other failures: the file's stored size and hash are cleared, so pass 1 re-reads it.
    """
    with UnitOfWork(conn):
        reasons = conn.execute(
            "SELECT reason FROM failures WHERE file_id = ?", (file_id,)
        ).fetchall()
        conn.execute("DELETE FROM failures WHERE file_id = ?", (file_id,))
        if any(str(row[0]) == FailureReason.OCR_FAILED for row in reasons):
            _requeue_ocr(conn, file_id)
        else:
            conn.execute(
                "UPDATE files SET size = ?, hash = NULL WHERE id = ?",
                (RETRY_STAMP_SIZE, file_id),
            )


def requeue_all(conn: IndexConnection) -> int:
    """Re-queue every failed file that has a row, in batches; return how many were queued.

    Each requeue deletes its failure row, so the loop ends when no such row is left.
    """
    queued = 0
    while True:
        rows = conn.execute(
            "SELECT file_id FROM failures WHERE file_id IS NOT NULL ORDER BY id LIMIT ?",
            (REQUEUE_BATCH,),
        ).fetchall()
        if not rows:
            return queued
        for row in rows:
            requeue_file(conn, int(str(row[0])))
            queued += 1


def _requeue_ocr(conn: IndexConnection, file_id: int) -> None:
    conn.execute(
        "UPDATE ocr_jobs SET state = 'pending', error = NULL, lease_until = NULL, worker = NULL "
        "WHERE file_id = ? AND state = 'failed'",
        (file_id,),
    )
    conn.execute("UPDATE files SET state = ? WHERE id = ?", (str(FileState.OCR_PENDING), file_id))
