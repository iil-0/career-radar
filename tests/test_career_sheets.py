import sys
import unittest
from uuid import uuid4

from career_radar.career_sheets import (
    BOOK_ID, HEADERS, RadarSheets, ScopeError, protect, unprotect,
)


class FakeSheets:
    def __init__(self):
        self.rows = [list(HEADERS), ['real-run', 'coordinator']]
        self.requests = []

    def __call__(self, method, suffix, params, body):
        self.requests.append((method, suffix, params))
        if method == 'POST':
            self.rows.append(body['values'][0][:])
            return {'updates': {'updatedRange': "'Scan Logs'!A3:J3", 'updatedRows': 1}}
        if method == 'PUT':
            self.rows[2][8] = body['values'][0][0]
            return {'updatedRange': "'Scan Logs'!I3", 'updatedCells': 1}
        if suffix.endswith('A1:J1'):
            return {'values': [self.rows[0]]}
        if suffix.endswith('A3:J3'):
            return {'values': [self.rows[2]]}
        if suffix.endswith('A2:J2'):
            return {'values': [self.rows[1]]}
        raise AssertionError((method, suffix))


class CareerSheetsTests(unittest.TestCase):
    def test_end_to_end_changes_only_new_test_row(self):
        transport = FakeSheets()
        radar = RadarSheets(transport)
        baseline = transport.rows[1][:]
        result = radar.integration_test()
        self.assertEqual(transport.rows[1], baseline)
        self.assertTrue(result['readback_verified'])
        self.assertEqual(result['range'], "'Scan Logs'!A3:J3")
        self.assertEqual(transport.rows[2][8], 'INTEGRATION_TEST_VERIFIED')
        self.assertTrue(all(s.startswith('/' + BOOK_ID + '/') for _, s, _ in transport.requests))
        self.assertEqual([p.get('valueInputOption') for m, _, p in transport.requests if m != 'GET'], ['RAW', 'RAW'])

    def test_out_of_scope_and_non_test_update_do_not_write(self):
        transport = FakeSheets()
        radar = RadarSheets(transport)
        with self.assertRaises(ScopeError):
            radar.append('History', ['x'])
        with self.assertRaises(ScopeError):
            radar.read('Another book', 'A1')
        with self.assertRaises(ScopeError):
            radar.update_test(2, 'INTEGRATION_TEST-' + uuid4().hex)
        self.assertTrue(all(method == 'GET' for method, _, _ in transport.requests))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows DPAPI is only available on Windows')
    def test_dpapi_roundtrip(self):
        value = b'test-only\x00nonce'
        encrypted = protect(value)
        self.assertNotIn(value, encrypted)
        self.assertEqual(unprotect(encrypted), value)


if __name__ == '__main__':
    unittest.main()
