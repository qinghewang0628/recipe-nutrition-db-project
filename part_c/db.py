"""One read-only PostgreSQL connection per request."""

import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


@contextmanager
def database():
    with psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=4,
        options="-c default_transaction_read_only=on -c statement_timeout=10000",
    ) as conn:
        yield conn
