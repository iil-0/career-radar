"""The same behaviour contract for the SQLite and PostgreSQL alias stores.

PostgreSQL tests run only when CAREER_RADAR_TEST_PG_DSN points at a disposable
database (CI starts one); otherwise they are skipped.
"""
import os
import tempfile
import unittest
from pathlib import Path

from career_radar.radar_data import AliasStore, OP, identity, plan
from tests.test_radar_data import JOB

PG_DSN = os.environ.get('CAREER_RADAR_TEST_PG_DSN')


class StoreContract:
    def store(self):
        raise NotImplementedError

    def setUp(self):
        self.a = identity('Example', 'https://example.org/jobs/1', '1', 'REQ-1').aliases()
        self.b = identity('Example', 'https://example.org/jobs/2', '1', 'REQ-2').aliases()

    def test_remember_and_never_rebind(self):
        with self.store() as s:
            self.assertTrue(s.remember(self.a, 'CR-1'))
            self.assertTrue(s.remember(self.a, 'CR-1'))
            self.assertFalse(s.remember(self.b, 'CR-2'))
            self.assertEqual(s.find(self.b), {'CR-1'})
            self.assertEqual(s.find([]), set())

    def test_batch_rolls_back_on_failure(self):
        with self.store() as s:
            with self.assertRaises(RuntimeError), s.transaction():
                s.remember(self.a, 'CR-1')
                raise RuntimeError('crash')
            self.assertEqual(s.find(self.a), set())
            with s.transaction():
                self.assertTrue(s.remember(self.a, 'CR-1'))
                self.assertFalse(s.remember(self.b, 'CR-2'))
        with self.store() as s:
            self.assertEqual(s.find(self.a), {'CR-1'})

    def test_moved_posting_keeps_id_through_planner(self):
        original = JOB | {'listing_id': None, 'employer_req_no': None}
        seeded = plan('job-listing-research', [original], {}, [])
        old = seeded['Opportunities'][0][0]
        snap = {'Opportunities': [list(OP)] + seeded['Opportunities']}
        with self.store() as s, s.transaction():
            plan('job-listing-research', [JOB], snap, [], s)
        with self.store() as s, s.transaction():
            moved = JOB | {'canonical_url': 'https://new.example/role/17', 'listing_id': '999'}
            result = plan('job-listing-research', [moved], snap, [], s)
        self.assertEqual(result['Opportunities'], [])
        self.assertEqual(result['Matches'][0][0], old)


class SqliteStore(StoreContract, unittest.TestCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'aliases.sqlite3'

    def store(self):
        return AliasStore(self.path)


@unittest.skipUnless(PG_DSN, 'set CAREER_RADAR_TEST_PG_DSN to run PostgreSQL tests')
class PostgresStore(StoreContract, unittest.TestCase):
    def setUp(self):
        super().setUp()
        import psycopg
        with psycopg.connect(PG_DSN, autocommit=True) as db:
            db.execute('DROP TABLE IF EXISTS opportunity_aliases')

    def store(self):
        from career_radar.pg_store import PgAliasStore
        return PgAliasStore(PG_DSN)


if __name__ == '__main__':
    unittest.main()
