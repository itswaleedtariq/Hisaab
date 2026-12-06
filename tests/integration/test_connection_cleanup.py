"""DEF-10: Database.close() closes the connections of every thread. Owner: Abdullah Rashid."""

import sqlite3
import threading

from hisaab.persistence.sqlite import Database


def test_close_closes_connections_opened_by_other_threads(tmp_path):
    db = Database(tmp_path / "c.db")
    opened, closed_seen = threading.Barrier(4), []
    go = threading.Event()

    def worker():
        conn = db.connection()
        opened.wait()
        go.wait(5)
        try:
            conn.execute("SELECT 1")
            closed_seen.append(False)
        except sqlite3.ProgrammingError:
            closed_seen.append(True)

    threads = [threading.Thread(target=worker) for _ in range(3)]
    for t in threads:
        t.start()
    opened.wait()
    db.close()
    go.set()
    for t in threads:
        t.join()
    assert closed_seen == [True, True, True]
