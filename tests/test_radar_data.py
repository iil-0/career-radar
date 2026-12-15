from datetime import datetime, timezone
import unittest
from career_radar.radar_data import canonical_url, days_left, identity, Index, plan, OP, MATCH, ISTANBUL

URL = 'https://example.org/jobs/17'
JOB = {'title':'Backend Engineer', 'employer':'Example', 'category':'job', 'listing_id':'17', 'employer_req_no':'REQ-17', 'canonical_url':URL, 'status':'open', 'eligibility':'eligible', 'deadline':'2027-01-31', 'dedupe':'new'}
EDU = {'envelope_version':'cr-edu-1','profile_id':'synthetic-demo','items':[{'identity':{'canonical_url':'https://example.org/students','cohort':'2027'},'dedupe':'new','opportunity':{'Provider / Company':'Example','Title':'Student Certificate','Type':'certification','Status':'start anytime','Diploma':'enrolled student'},'match':{'Eligibility':'unverified — student pack','Learning fit /100':'80 (partial)','Notification status':'proposed'}}]}

class TestData(unittest.TestCase):
    def test_urls(self):
        self.assertEqual(canonical_url('http://WWW.example.org/Tr/Role/?utm_medium=social&page=17&fid=9#desc'), 'https://example.org/Tr/Role?fid=9&page=17')
        with self.assertRaises(ValueError): canonical_url('https://user:pass@example.org/path')
        self.assertNotEqual(canonical_url('https://example.org/a?id=1'),canonical_url('https://example.org/a?id=2'))

    def test_clock(self):
        now=datetime(2026,12,13,22,tzinfo=timezone.utc)
        self.assertEqual(days_left('2026-12-14',now),0)
        self.assertEqual(days_left('2026-12-13T22:30:00Z',now),0)
        self.assertEqual(days_left('2026-12-13',now),-1)
        self.assertIsNone(days_left('rolling',now))
        self.assertIsNone(days_left('2026-12-13T22:30:00',now))

    def test_identity_uses_cohort_and_aliases(self):
        a=identity('Example', URL+'?utm_campaign=x','17','REQ-17','2027')
        b=identity('example', URL,'17','req-17','2027')
        self.assertEqual(a.id,b.id)
        self.assertNotEqual(a.id,identity('Example',URL,'17','REQ-17','2028').id)
        idx=Index(); idx.add(a,'Reported')
        self.assertEqual(idx.find(identity('Example','https://another.example/jobs/17',None,'REQ-17','2027')),{'Reported'})
        self.assertFalse(idx.find(identity('Example',URL,'17','REQ-17','2028')))
        self.assertFalse(idx.find(identity('Other','https://other.example/jobs/17','17',None,'2027')))

    def test_replay_and_partial_recovery(self):
        snap={}
        a=plan('job-listing-research',[JOB,JOB],snap,[])
        self.assertEqual(len(a['Opportunities']),1)
        self.assertEqual(len(a['Matches']),1)
        self.assertEqual(a['Opportunities'][0][0],a['Matches'][0][0])
        snap['Opportunities']=[list(OP)]+a['Opportunities']
        b=plan('job-listing-research',[JOB],snap,[])
        self.assertEqual((len(b['Opportunities']),len(b['Matches'])),(0,1))
        snap['Matches']=[list(MATCH)]+b['Matches']
        c=plan('job-listing-research',[JOB],snap,[])
        self.assertEqual((c['Opportunities'],c['Matches']),([],[]))
        snap['Matches']=[list(MATCH)]+b['Matches']
        other=dict(JOB, canonical_url='https://other.example/changed',listing_id='elsewhere')
        result=plan('job-listing-research',[other],snap,[])
        self.assertEqual(result['Opportunities'],[])

    def test_new_identity_details_keep_existing_id_across_invocations(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from career_radar.radar_data import AliasStore
        original = JOB | {'listing_id':None, 'employer_req_no':None}
        seeded=plan('job-listing-research',[original],{},[])
        old=seeded['Opportunities'][0][0]
        snap={'Opportunities':[list(OP)]+seeded['Opportunities']}
        with TemporaryDirectory() as td:
            path=Path(td)/'aliases.sqlite3'
            with AliasStore(path) as store:
                a=plan('job-listing-research',[JOB],snap,[],store)
                self.assertEqual(a['Opportunities'],[])
                self.assertEqual(a['Matches'][0][0],old)
            with AliasStore(path) as store:
                changed=JOB | {'canonical_url':'https://new.example/role/17','listing_id':'999'}
                b=plan('job-listing-research',[changed],snap,[],store)
                self.assertEqual(b['Opportunities'],[])
                self.assertEqual(b['Matches'][0][0],old)
                probe=identity('Example',URL,'17','REQ-17')
                self.assertFalse(store.remember(probe.aliases(),'different-id'))
                self.assertEqual(store.find(probe.aliases()),{old})

    def test_edu_gate_and_known_block(self):
        a=plan('education-opportunity-research',EDU,{},[])
        self.assertEqual(a['Opportunities'][0][14],'not stated')
        self.assertEqual(a['Matches'][0][5],'')
        self.assertIn('pending review',a['Matches'][0][10])
        known=[{'provider':'Example','title':'Student Certificate','status':'Ongoing'}]
        b=plan('education-opportunity-research',EDU,{},known)
        self.assertEqual((b['Opportunities'],b['Matches']),([],[]))

    def test_replay_of_scan_log(self):
        payload = EDU | {'run_id':'RUN-DEMO','scan_log':{'Run ID':'RUN-DEMO','Agent':'research-worker','Status':'COMPLETE','New verified':1,'Notification status':'sent'}}
        first=plan('education-opportunity-research',payload,{},[])
        self.assertEqual(first['Scan Logs'][0][0],'RUN-DEMO')
        self.assertEqual(first['Scan Logs'][0][9],'NOT_SENT')
        snap={'Scan Logs':[[*first['Log columns']]]+first['Scan Logs']}
        self.assertEqual(plan('education-opportunity-research',payload,snap,[])['Scan Logs'],[])

    def test_old_handoff_requires_review_and_never_writes(self):
        old={'opportunities':[{'Provider / Company':'MongoDB','Title':'MongoDB for Students'}], 'matches':[], 'scan_log':{'Run ID':'ACCEPTANCE_TEST-demo'}}
        a=plan('education-opportunity-research',old,{},[])
        self.assertEqual(a['Opportunities'],[])
        self.assertTrue(a['Review'])

    def test_cohort_editions_are_not_merged_silently(self):
        edition=JOB | {'cohort':'2027'}
        seeded=plan('job-listing-research',[edition],{},[])
        snap={'Opportunities':[list(OP)]+seeded['Opportunities']}
        bare=plan('job-listing-research',[JOB],snap,[])
        self.assertEqual(bare['Opportunities'],[])
        self.assertIn('candidate has no cohort but a known edition exists; verify before assigning an ID',bare['Review'][0]['reason'])
        seeded=plan('job-listing-research',[JOB],{},[])
        snap={'Opportunities':[list(OP)]+seeded['Opportunities']}
        dated=plan('job-listing-research',[edition],snap,[])
        self.assertEqual(dated['Opportunities'],[])
        self.assertIn('possible existing edition without cohort; verify before assigning an ID',dated['Review'][0]['reason'])
        other=plan('job-listing-research',[JOB | {'canonical_url':'https://example.org/jobs/18','listing_id':'18','employer_req_no':'REQ-18'}],snap,[])
        self.assertEqual(len(other['Opportunities']),1)

    def test_one_malformed_listing_does_not_reject_the_batch(self):
        broken={k:v for k,v in JOB.items() if k!='canonical_url'} | {'title':'Broken listing'}
        other=JOB | {'canonical_url':'https://example.org/jobs/18','listing_id':'18','employer_req_no':'REQ-18','title':'Data Engineer'}
        a=plan('job-listing-research',[JOB,broken,'not an object',other],{},[])
        self.assertEqual([r[3] for r in a['Opportunities']],['Backend Engineer','Data Engineer'])
        self.assertEqual(a['Review'][0],{'title':'Broken listing','reason':'missing required field(s): canonical_url'})
        self.assertEqual(a['Review'][1]['reason'],'listing is not a JSON object')
        self.assertTrue(plan('job-listing-research',{'profile_id':'synthetic-demo','items':'oops'},{},[])['Review'])

if __name__=='__main__': unittest.main()
