"""Duplicate-detection edge cases beyond the basic replay tests."""
import random
import unittest

from career_radar.radar_data import AliasStore, OP, canonical_url, identity, plan

BASE = {'title': 'Data Engineer', 'employer': 'Example', 'category': 'job', 'status': 'open',
        'eligibility': 'eligible', 'dedupe': 'new', 'canonical_url': 'https://example.org/jobs/7'}


def noisy(url, rng):
    """Add only noise that must not change the canonical URL."""
    scheme, rest = url.split('://', 1)
    host, path = rest.split('/', 1)
    path, _, query = path.partition('?')
    host = rng.choice([host, 'www.' + host, host.upper(), 'WWW.' + host.upper()])
    scheme = rng.choice(['http', 'https'])
    if rng.random() < .5:
        host += ':443' if scheme == 'https' else ':80'  # default port of the chosen scheme
    path = '/' + path + rng.choice(['', '/'])
    params = [p for p in query.split('&') if p]
    params += [f'utm_{k}={rng.randint(1, 99)}' for k in rng.sample(['source', 'medium', 'campaign'], 2)]
    params += rng.sample(['gclid=x', 'fbclid=y', 'ref=z', 'trk=w'], 2)
    rng.shuffle(params)
    return f'{scheme}://{host}{path}?{"&".join(params)}#{rng.choice(["", "apply", "desc"])}'


class DuplicateDetection(unittest.TestCase):
    def test_url_noise_never_changes_canonical_url(self):
        rng = random.Random(7)
        for i in range(500):
            url = f'https://jobs{i % 9}.example.org/postings/{i}/role?id={i}&lang=tr'
            with self.subTest(i=i):
                self.assertEqual(canonical_url(noisy(url, rng)), canonical_url(url))

    def test_meaningful_differences_are_kept(self):
        self.assertNotEqual(canonical_url('https://example.org/tr/jobs/7'), canonical_url('https://example.org/en/jobs/7'))
        self.assertNotEqual(canonical_url('https://example.org/jobs?id=7'), canonical_url('https://example.org/jobs?id=8'))
        self.assertNotEqual(canonical_url('https://example.org/Jobs/7'), canonical_url('https://example.org/jobs/7'))
        self.assertNotEqual(canonical_url('https://example.org:8443/jobs/7'), canonical_url('https://example.org/jobs/7'))

    def test_unicode_host_is_normalized_to_idna(self):
        self.assertEqual(canonical_url('https://örnek.example/ilan/1'), 'https://xn--rnek-4qa.example/ilan/1')
        self.assertEqual(identity('Örnek A.Ş.', 'https://örnek.example/ilan/1').id,
                         identity('ÖRNEK A.Ş.', 'https://ÖRNEK.example/ilan/1/').id)

    def test_same_requisition_at_another_company_is_a_new_opportunity(self):
        a = plan('job-listing-research', [BASE | {'employer_req_no': 'REQ-1'},
                                          BASE | {'employer': 'Other', 'employer_req_no': 'REQ-1',
                                                  'canonical_url': 'https://other.example/jobs/1'}], {}, [])
        self.assertEqual(len(a['Opportunities']), 2)

    def test_same_listing_id_on_another_host_is_a_new_opportunity(self):
        a = plan('job-listing-research', [BASE | {'listing_id': '7'},
                                          BASE | {'listing_id': '7', 'canonical_url': 'https://board.example/jobs/7'}], {}, [])
        self.assertEqual(len(a['Opportunities']), 2)

    def test_same_listing_id_on_same_host_with_new_path_is_the_same_opportunity(self):
        a = plan('job-listing-research', [BASE | {'listing_id': '7'},
                                          BASE | {'listing_id': '7', 'canonical_url': 'https://example.org/careers/7-data-engineer'}], {}, [])
        self.assertEqual(len(a['Opportunities']), 1)

    def test_known_application_blocks_a_new_row_by_title_and_provider(self):
        known = [{'provider': 'Example', 'title': 'DATA  engineer', 'status': 'Applied'}]
        a = plan('job-listing-research', [BASE], {}, known)
        self.assertEqual(a['Opportunities'], [])
        self.assertIn('Applied', a['Review'][0]['reason'])
        other = plan('job-listing-research', [BASE | {'employer': 'Another'}], {}, known)
        self.assertEqual(len(other['Opportunities']), 1)

    def test_historical_external_id_needs_manual_reconciliation(self):
        snap = {'History': [['Opportunity', 'Company / Provider', 'External ID'], ['Old role', 'Example', 'REQ-9 / 4410']]}
        a = plan('job-listing-research', [BASE | {'employer_req_no': 'REQ-9'}], snap, [])
        self.assertEqual(a['Opportunities'], [])
        self.assertIn('historical external ID (manual reconciliation)', a['Review'][0]['reason'])

    def test_identity_matching_two_existing_rows_is_not_merged(self):
        first = plan('job-listing-research', [BASE | {'listing_id': '7'}], {}, [])
        second = plan('job-listing-research', [BASE | {'canonical_url': 'https://ats.example/p/1', 'employer_req_no': 'REQ-7'}], {}, [])
        snap = {'Opportunities': [list(OP)] + first['Opportunities'] + second['Opportunities']}
        both = BASE | {'listing_id': '7', 'employer_req_no': 'REQ-7', 'canonical_url': 'https://example.org/jobs/7'}
        a = plan('job-listing-research', [both], snap, [])
        self.assertEqual((a['Opportunities'], a['Matches']), ([], []))
        self.assertIn('identity collides with multiple existing rows', a['Review'][0]['reason'])

    def test_alias_store_never_rebinds(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, AliasStore(Path(tmp) / 'a.sqlite3') as store:
            ident = identity('Example', BASE['canonical_url'], '7', 'REQ-7')
            self.assertTrue(store.remember(ident.aliases(), 'CR-1'))
            self.assertTrue(store.remember(ident.aliases(), 'CR-1'))
            self.assertFalse(store.remember(ident.aliases(), 'CR-2'))
            self.assertEqual(store.find(ident.aliases()), {'CR-1'})


if __name__ == '__main__':
    unittest.main()
