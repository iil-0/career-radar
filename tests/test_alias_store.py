import tempfile
import unittest
from pathlib import Path

from career_radar.radar_data import AliasStore, identity


class AliasStoreTransactions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'aliases.sqlite3'
        self.a = identity('Example', 'https://example.org/jobs/1', '1', 'REQ-1').aliases()
        self.b = identity('Example', 'https://example.org/jobs/2', '1', 'REQ-2').aliases()  # shares listing ID 1

    def test_batch_keeps_no_rebind_guarantee(self):
        with AliasStore(self.path) as store, store.transaction():
            self.assertTrue(store.remember(self.a, 'CR-1'))
            self.assertFalse(store.remember(self.b, 'CR-2'))
        with AliasStore(self.path) as store:
            self.assertEqual(store.find(self.a), {'CR-1'})
            self.assertEqual(store.find(self.b), {'CR-1'})

    def test_failed_run_leaves_store_unchanged(self):
        with AliasStore(self.path) as store:
            with self.assertRaises(RuntimeError), store.transaction():
                store.remember(self.a, 'CR-1')
                raise RuntimeError('crash mid-run')
            self.assertEqual(store.find(self.a), set())
            self.assertTrue(store.remember(self.a, 'CR-1'))

    def test_lookup_uses_primary_key_index(self):
        with AliasStore(self.path) as store:
            plan = ' '.join(row[-1] for row in store.db.execute(
                'EXPLAIN QUERY PLAN SELECT DISTINCT opportunity_id FROM aliases WHERE alias IN (?,?)', ('x', 'y')))
        self.assertIn('USING INDEX', plan)
        self.assertNotIn('SCAN aliases', plan)


if __name__ == '__main__':
    unittest.main()
