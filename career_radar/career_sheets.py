"""Career Radar Sheets API client. No Drive API, no arbitrary workbook IDs."""
import argparse
import os
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote
from uuid import uuid4
import logging
import time

from . import logs

BOOK_ID = os.environ.get('CAREER_RADAR_SHEET_ID', '')
SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
KEY_FILE = Path(os.environ.get('CAREER_RADAR_DPAPI_FILE') or Path.home() / '.career-radar' / 'service-account.dpapi')
HEADERS = ('Run ID', 'Agent', 'Scheduled at', 'Started at', 'Completed at', 'Sources checked', 'New verified', 'Access errors', 'Status', 'Notification status')
WRITE_TABS = {'Scan Logs': ('J', 10), 'Matches': ('K', 11), 'Opportunities': ('Y', 25)}
READ_TABS = frozenset(WRITE_TABS) | {'Dashboard', 'Applications', 'History', 'Watchlist'}
A1 = re.compile(r'[A-Z]{1,3}[1-9][0-9]*(?::[A-Z]{1,3}(?:[1-9][0-9]*)?)?')
TEST_ID = re.compile(r'INTEGRATION_TEST-[a-f0-9]{32}')


class ScopeError(Exception):
    pass


class ApiError(Exception):
    """status is the HTTP status, or None when no response arrived (network error, timeout)."""
    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


TRANSIENT = frozenset({None, 429, 500, 502, 503, 504})


class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.c_void_p)]


def _dpapi(value, encrypt):
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    fn = crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(value)
    source = Blob(len(value), ctypes.addressof(buffer))
    result = Blob()
    try:
        # UI forbidden, current-user scope (do not set LOCAL_MACHINE).
        if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.memset(source.data, 0, source.size)
        if result.data:
            ctypes.memset(result.data, 0, result.size)
            kernel.LocalFree(result.data)


def protect(value):
    return _dpapi(value, True)


def unprotect(value):
    return _dpapi(value, False)


def _credentials(raw):
    from google.oauth2.service_account import Credentials
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get('type') != 'service_account' or
            data.get('token_uri') != TOKEN_URL or data.get('universe_domain', 'googleapis.com') != 'googleapis.com'):
        raise ScopeError('Expected a Google Service Account JSON with the standard Google token endpoint.')
    return Credentials.from_service_account_info(data, scopes=[SCOPE], always_use_jwt_access=False)


def import_key(source):
    if not source.is_absolute() or not source.is_file() or not 0 < source.stat().st_size <= 32768:
        raise ScopeError('Provide the exact absolute path of a valid local JSON file.')
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    raw = source.read_bytes()
    _credentials(raw)
    encrypted = protect(raw)
    if unprotect(encrypted) != raw:
        raise ScopeError('Credential encryption verification failed.')
    # Exclusive creation: never replace an existing credential.
    with KEY_FILE.open('xb') as stream:
        stream.write(encrypted)
    return {'credential_stored': True, 'protection': 'Windows DPAPI / CurrentUser'}


def transport():
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', BOOK_ID):
        raise ScopeError('Set CAREER_RADAR_SHEET_ID to the one workbook authorized for this process.')
    from google.auth.transport.requests import AuthorizedSession
    creds = _credentials(unprotect(KEY_FILE.read_bytes()))
    # No automatic replay on auth errors, no redirects. One write request per call.
    session = AuthorizedSession(creds, refresh_status_codes=(), max_refresh_attempts=0, refresh_timeout=12)

    import requests

    def request(method, suffix, params, body):
        try:
            res = session.request(method, 'https://sheets.googleapis.com/v4/spreadsheets' + suffix,
                                  params=params, json=body, timeout=15, allow_redirects=False)
        except requests.RequestException as exc:
            raise ApiError(f'Sheets API {method}: no response ({type(exc).__name__}).') from None
        with res:
            if res.status_code != 200:
                raise ApiError(f'Sheets API {method}: HTTP {res.status_code}.', res.status_code,
                               _retry_after(res.headers.get('Retry-After')))
            return res.json()

    return request


def _retry_after(value):
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return None


class RadarSheets:
    """Reads retry transient failures with capped exponential backoff.

    Writes are never retried automatically: a timeout after an append may still
    have written the row, so the caller must reconcile by read-back first.
    """
    def __init__(self, request, *, sleep=time.sleep, max_attempts=3, base_delay=1.0, max_delay=30.0):
        self.request = request
        self.sleep = sleep
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay

    def _send(self, method, tab, suffix, params, body):
        attempts = self.max_attempts if method == 'GET' else 1
        for attempt in range(1, attempts + 1):
            with logs.timer() as t:
                try:
                    result = self.request(method, suffix, params, body)
                except ApiError as exc:
                    error = exc
                else:
                    error = None
            if error is None:
                logs.event('sheets.request', method=method, tab=tab, attempt=attempt, status=200, duration_ms=t.ms)
                return result
            retry = method == 'GET' and error.status in TRANSIENT and attempt < attempts
            logs.event('sheets.request', logging.WARNING, method=method, tab=tab, attempt=attempt,
                       status=error.status, duration_ms=t.ms, retry=retry,
                       action=None if method == 'GET' else 'no automatic retry; reconcile by read-back')
            if not retry:
                raise error
            delay = min(self.max_delay, error.retry_after if error.retry_after is not None
                        else self.base_delay * 2 ** (attempt - 1))
            self.sleep(delay)

    def _call(self, method, tab, cells, *, params=None, body=None, append=False):
        if tab not in READ_TABS or not A1.fullmatch(cells):
            raise ScopeError('Tab or A1 range is outside the Career Radar allowlist.')
        a1 = f"'{tab}'!{cells}"
        # A1 ! and quotes are safe for the fixed, allowlisted tab names only.
        suffix = '/' + BOOK_ID + '/values/' + quote(a1, safe="'!: ").replace(' ', '%20')
        return self._send(method, tab, suffix + (':append' if append else ''), params or {}, body)

    def read(self, tab, cells):
        return self._call('GET', tab, cells, params={'valueRenderOption': 'UNFORMATTED_VALUE'}).get('values', [])

    def append(self, tab, row):
        if tab not in WRITE_TABS:
            raise ScopeError('This tab is read-only.')
        end, width = WRITE_TABS[tab]
        if (not isinstance(row, list) or len(row) != width or
                not isinstance(row[0], str) or not row[0].strip() or
                any(type(x) not in (str, int, float, bool) for x in row)):
            raise ScopeError('Expected one full-width row with a nonempty identifier.')
        return self._call('POST', tab, f'A1:{end}', append=True,
                          params={'valueInputOption': 'RAW', 'insertDataOption': 'INSERT_ROWS'},
                          body={'majorDimension': 'ROWS', 'values': [row]}).get('updates', {})

    def update_test(self, row_number, run_id):
        if type(row_number) is not int or row_number < 2 or not TEST_ID.fullmatch(run_id):
            raise ScopeError('Update is limited to an explicitly marked integration test row.')
        values = self.read('Scan Logs', f'A{row_number}:J{row_number}')
        if (len(values) != 1 or len(values[0]) != 10 or values[0][0] != run_id or
                values[0][8] != 'INTEGRATION_TEST'):
            raise ScopeError('Test row identity or status does not match; no update performed.')
        return self._call('PUT', 'Scan Logs', f'I{row_number}', params={'valueInputOption': 'RAW'},
                          body={'majorDimension': 'ROWS', 'values': [['INTEGRATION_TEST_VERIFIED']]})

    def integration_test(self):
        if self.read('Scan Logs', 'A1:J1') != [list(HEADERS)]:
            raise ScopeError('Scan Logs headers differ; no test row was added.')
        run_id = 'INTEGRATION_TEST-' + uuid4().hex
        now = datetime.now(timezone.utc).isoformat(timespec='seconds')
        row = [run_id, 'coordinator', '', now, '', 0, 0, 0, 'INTEGRATION_TEST', 'NOT_SENT']
        # Emit the nonsecret identifier before any write, for reconciliation on failure.
        print('Testing run ID: ' + run_id, file=sys.stderr, flush=True)
        updates = self.append('Scan Logs', row)
        target = updates.get('updatedRange', '')
        match = re.fullmatch(r"(?:'Scan Logs'|Scan Logs)!A([1-9][0-9]*):J\1", target)
        if not match or int(match[1]) < 2 or updates.get('updatedRows') != 1:
            raise ScopeError('Append response could not be verified; no update performed.')
        n = int(match[1])
        if self.read('Scan Logs', f'A{n}:J{n}') != [row]:
            raise ScopeError('Append readback differs; no update performed.')
        result = self.update_test(n, run_id)
        if (result.get('updatedCells') != 1 or result.get('updatedRange') not in
                (f"'Scan Logs'!I{n}", f'Scan Logs!I{n}')):
            raise ScopeError('Update response could not be verified.')
        row[8] = 'INTEGRATION_TEST_VERIFIED'
        if self.read('Scan Logs', f'A{n}:J{n}') != [row]:
            raise ScopeError('Post-update independent readback differs.')
        return {'run_id': run_id, 'range': target, 'status': row[8], 'read_verified': True,
                'append_verified': True, 'update_verified': True, 'readback_verified': True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('import-key').add_argument('source', type=Path)
    read = sub.add_parser('read')
    read.add_argument('tab', choices=sorted(READ_TABS))
    read.add_argument('a1')
    append = sub.add_parser('append')
    append.add_argument('tab', choices=sorted(WRITE_TABS))
    append.add_argument('row_json', help='One JSON array of cell values, not formulas.')
    update = sub.add_parser('update-test')
    update.add_argument('row_number', type=int)
    update.add_argument('run_id')
    sub.add_parser('integration-test')
    args = p.parse_args()
    logs.configure()
    try:
        if args.command == 'import-key':
            result = import_key(args.source)
        else:
            radar = RadarSheets(transport())
            if args.command == 'read':
                result = radar.read(args.tab, args.a1)
            elif args.command == 'append':
                result = radar.append(args.tab, json.loads(args.row_json))
            elif args.command == 'update-test':
                result = radar.update_test(args.row_number, args.run_id)
            else:
                result = radar.integration_test()
    except (ScopeError, ApiError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:  # Never print remote bodies, credentials or raw tracebacks.
        print(f'Career Radar client failed ({type(exc).__name__}); no automatic write retry.', file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
