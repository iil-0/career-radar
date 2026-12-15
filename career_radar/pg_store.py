"""PostgreSQL alias store with the same interface as radar_data.AliasStore.

Optional: install with `pip install -r requirements-postgres.txt` and set
CAREER_RADAR_ALIAS_DSN (for example postgresql://user@localhost/career_radar).
The primary key on alias is the real no-rebind guarantee; concurrent writers
are serialized per run with a transaction-level advisory lock.
"""
from contextlib import contextmanager
import json

SCHEMA = '''
CREATE TABLE IF NOT EXISTS opportunity_aliases (
    alias          TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS opportunity_aliases_id ON opportunity_aliases (opportunity_id);
'''
LOCK_KEY = 0x43525f414c494153  # 'CR_ALIAS': one writer at a time across processes


class PgAliasStore:
    def __init__(self, dsn):
        self.dsn = dsn
        self._batch = False

    def __enter__(self):
        import psycopg
        self.db = psycopg.connect(self.dsn, autocommit=True)
        with self.db.transaction():
            self.db.execute('SELECT pg_advisory_xact_lock(%s)', (LOCK_KEY,))
            self.db.execute(SCHEMA)
        return self

    def __exit__(self, *exc):
        self.db.close()

    @contextmanager
    def transaction(self):
        with self.db.transaction():
            self.db.execute('SELECT pg_advisory_xact_lock(%s)', (LOCK_KEY,))
            self._batch = True
            try:
                yield self
            finally:
                self._batch = False

    @staticmethod
    def _key(alias):
        return json.dumps(alias, ensure_ascii=False, separators=(',', ':'))

    def find(self, aliases):
        keys = [self._key(alias) for alias in aliases]
        if not keys:
            return set()
        rows = self.db.execute('SELECT DISTINCT opportunity_id FROM opportunity_aliases WHERE alias = ANY(%s)', (keys,))
        return {row[0] for row in rows}

    def _bind(self, aliases, key):
        if self.find(aliases) - {key}:
            return False
        with self.db.cursor() as cur:
            cur.executemany('INSERT INTO opportunity_aliases (alias, opportunity_id) VALUES (%s, %s) '
                            'ON CONFLICT (alias) DO NOTHING', [(self._key(alias), key) for alias in aliases])
        return True

    def remember(self, aliases, key):
        aliases = tuple(aliases)
        if self._batch:
            return self._bind(aliases, key)
        with self.db.transaction():
            self.db.execute('SELECT pg_advisory_xact_lock(%s)', (LOCK_KEY,))
            return self._bind(aliases, key)


def open_store(path):
    """PostgreSQL when CAREER_RADAR_ALIAS_DSN is set, otherwise the local SQLite file."""
    import os
    dsn = os.environ.get('CAREER_RADAR_ALIAS_DSN')
    if dsn:
        return PgAliasStore(dsn)
    from .radar_data import AliasStore
    return AliasStore(path)
