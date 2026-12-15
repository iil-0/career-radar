"""API failure scenarios: reads retry transient errors, writes never retry."""
import io
import json
import logging
import unittest

from career_radar import logs
from career_radar.career_sheets import HEADERS, ApiError, RadarSheets


class Flaky:
    """Fails with the given errors in order, then answers."""
    def __init__(self, *errors, answer=None):
        self.errors = list(errors)
        self.answer = answer if answer is not None else {'values': [list(HEADERS)]}
        self.calls = []

    def __call__(self, method, suffix, params, body):
        self.calls.append(method)
        if self.errors:
            raise self.errors.pop(0)
        return self.answer


class Retry(unittest.TestCase):
    def setUp(self):
        self.stream = io.StringIO()
        handler = logging.StreamHandler(self.stream)
        handler.setFormatter(logs.JsonFormatter())
        logs.LOGGER.addHandler(handler)
        logs.LOGGER.setLevel(logging.INFO)
        self.addCleanup(logs.LOGGER.removeHandler, handler)
        self.sleeps = []

    def radar(self, transport):
        return RadarSheets(transport, sleep=self.sleeps.append)

    def events(self):
        return [json.loads(line) for line in self.stream.getvalue().splitlines()]

    def test_read_retries_transient_errors_with_backoff(self):
        transport = Flaky(ApiError('busy', 503), ApiError('no response', None))
        self.assertEqual(self.radar(transport).read('Scan Logs', 'A1:J1'), [list(HEADERS)])
        self.assertEqual(transport.calls, ['GET', 'GET', 'GET'])
        self.assertEqual(self.sleeps, [1.0, 2.0])
        statuses = [(e['attempt'], e['status'], e.get('retry')) for e in self.events()]
        self.assertEqual(statuses, [(1, 503, True), (2, None, True), (3, 200, None)])

    def test_retry_after_header_is_respected_and_capped(self):
        transport = Flaky(ApiError('slow down', 429, retry_after=7), ApiError('slow down', 429, retry_after=900))
        self.radar(transport).read('Scan Logs', 'A1:J1')
        self.assertEqual(self.sleeps, [7, 30.0])

    def test_read_gives_up_after_max_attempts(self):
        transport = Flaky(*[ApiError('down', 500)] * 3)
        with self.assertRaises(ApiError):
            self.radar(transport).read('Scan Logs', 'A1:J1')
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(len(self.sleeps), 2)

    def test_permanent_errors_are_not_retried(self):
        for status in (400, 401, 403, 404):
            with self.subTest(status=status):
                transport = Flaky(ApiError('no', status))
                with self.assertRaises(ApiError):
                    self.radar(transport).read('Scan Logs', 'A1:J1')
                self.assertEqual(transport.calls, ['GET'])

    def test_writes_are_never_retried(self):
        row = ['RUN-1', 'coordinator', '', '', '', 0, 0, 0, 'COMPLETE', 'NOT_SENT']
        for error in (ApiError('timeout', None), ApiError('busy', 503)):
            with self.subTest(status=error.status):
                transport = Flaky(error)
                with self.assertRaises(ApiError):
                    self.radar(transport).append('Scan Logs', row)
                self.assertEqual(transport.calls, ['POST'])
        self.assertEqual(self.sleeps, [])
        self.assertIn('reconcile by read-back', self.events()[-1]['action'])

    def test_logs_contain_no_cell_values(self):
        self.radar(Flaky(answer={'values': [['secret-looking-value']]})).read('Scan Logs', 'A2:J2')
        self.assertNotIn('secret-looking-value', self.stream.getvalue())


if __name__ == '__main__':
    unittest.main()
