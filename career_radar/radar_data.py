"""Read-only Career Radar ingestion planner. Never writes to Sheets."""
import argparse
from contextlib import contextmanager
import os
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from zoneinfo import ZoneInfo

PROFILE_ID = os.environ.get('CAREER_RADAR_PROFILE_ID', 'synthetic-demo')
ISTANBUL = ZoneInfo('Europe/Istanbul')
OP = tuple('Opportunity ID|Type|Provider / Company|Title|Career path|Country / City|Work mode|Source URL|Apply URL|Published date|Deadline|Verified at|Status|Experience|Diploma|Mandatory internship|University SGK|Days/week|Remote country scope|Visa sponsorship|Cost / voucher|Learning hours|Prerequisites|Evidence / notes|Found by'.split('|'))
MATCH = tuple('Opportunity ID|Profile ID|Eligibility|Job fit /100|ATS estimate /100|Learning fit /100|Matched evidence|Missing skills|Cover letter draft|Evaluated at|Notification status'.split('|'))
LOG = tuple('Run ID|Agent|Scheduled at|Started at|Completed at|Sources checked|New verified|Access errors|Status|Notification status'.split('|'))
RANGES = {'Opportunities':'Y','Matches':'K','History':'F','Applications':'G','Watchlist':'G','Scan Logs':'J'}
TRACKING = {'gclid','fbclid','trk','trkinfo','ref','source','msclkid','mc_cid','mc_eid'}


def canonical_url(value):
    u = urlsplit(value.strip())
    if (u.scheme.lower() not in ('http','https') or not u.hostname or u.username is not None or
            u.password is not None or '\\' in value or any(ord(c)<32 for c in value)):
        raise ValueError('Expected a clean HTTP(S) source URL')
    host = u.hostname.encode('idna').decode('ascii').lower().removeprefix('www.')
    if ':' in host: host = '['+host+']'
    if u.port not in (None, 80 if u.scheme=='http' else 443): host += f':{u.port}'
    query = urlencode(sorted((k,v) for k,v in parse_qsl(u.query,keep_blank_values=True)
                             if k.lower() not in TRACKING and not k.lower().startswith('utm_')))
    return urlunsplit(('https',host,u.path.rstrip('/') or '/',query,''))


def days_left(deadline, now=None):
    if not deadline: return None
    now = datetime.now(ISTANBUL) if now is None else now
    if now.utcoffset() is None: raise ValueError('Current time needs an offset')
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',deadline):
            target = date.fromisoformat(deadline)
        else:
            stamp = datetime.fromisoformat(deadline)
            if stamp.utcoffset() is None: return None
            target = stamp.astimezone(ISTANBUL).date()
    except (ValueError, TypeError):
        return None
    return (target - now.astimezone(ISTANBUL).date()).days


def norm(x):
    return ' '.join(unicodedata.normalize('NFKC',str(x or '')).casefold().split())


def title_key(x):
    return ' '.join(re.findall(r'\w+',norm(x),re.UNICODE))


@dataclass(frozen=True)
class Identity:
    provider: str
    url: str
    source: str
    requisition: str
    cohort: str

    def aliases(self):
        keys = {('url',self.url,self.cohort)}
        if self.source:
            keys.add(('source',urlsplit(self.url).hostname,self.source,self.cohort))
        if self.requisition:
            keys.add(('req',self.provider,self.requisition,self.cohort))
        return keys

    @property
    def id(self):
        parts = [self.provider,self.url,self.source,self.requisition,self.cohort]
        return 'CR-'+sha256(json.dumps(parts,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:32]


def identity(provider,url,source=None,requisition=None,cohort=None):
    if not norm(provider): raise ValueError('Missing provider')
    return Identity(norm(provider),canonical_url(url),norm(source),norm(requisition),norm(cohort))


class Index:
    def __init__(self):
        self.keys = {}
        self.editions = set()  # aliases without cohort that have at least one known cohort
    def add(self, item, value):
        for alias in item.aliases():
            self.keys.setdefault(alias,set()).add(value)
            if alias[-1]: self.editions.add(alias[:-1])
    def find(self, item):
        return {value for alias in item.aliases() for value in self.keys.get(alias,())}
    def has_edition(self, item):
        """True if any alias of item is known with a non-empty cohort (O(aliases), not O(index))."""
        return any(alias[:-1] in self.editions for alias in item.aliases())


class AliasStore:
    """Durable local bindings to existing Sheets IDs; never reassign an alias.

    By default every remember() is its own BEGIN IMMEDIATE transaction. Inside
    `with store.transaction():` all bindings of a run share one transaction:
    the no-rebind check still sees every earlier binding, and a crash simply
    leaves the store as it was before the run (planning is idempotent).
    """
    def __init__(self, path):
        self.path = path
        self._batch = False

    def __enter__(self):
        self.db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        self.db.execute('CREATE TABLE IF NOT EXISTS aliases (alias TEXT PRIMARY KEY, opportunity_id TEXT NOT NULL)')
        return self

    def __exit__(self, *exc):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        self._batch = True
        try:
            yield self
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        else:
            self.db.execute('COMMIT')
        finally:
            self._batch = False

    @staticmethod
    def _key(alias):
        return json.dumps(alias,ensure_ascii=False,separators=(',',':'))

    def find(self, aliases):
        keys = [self._key(alias) for alias in aliases]
        if not keys: return set()
        # One indexed lookup (primary key) for all aliases of an identity.
        return {row[0] for row in self.db.execute(
            'SELECT DISTINCT opportunity_id FROM aliases WHERE alias IN (%s)' % ','.join('?'*len(keys)), keys)}

    def _bind(self, aliases, key):
        if self.find(aliases)-{key}:
            return False
        self.db.executemany('INSERT OR IGNORE INTO aliases VALUES (?,?)',
                            ((self._key(alias),key) for alias in aliases))
        return True

    def remember(self, aliases, key):
        aliases = tuple(aliases)
        if self._batch:
            return self._bind(aliases, key)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            bound = self._bind(aliases, key)
        except BaseException:
            self.db.execute('ROLLBACK'); raise
        self.db.execute('COMMIT')
        return bound


def rowmap(rows, required=()):
    if not rows: return []
    head = rows[0]
    if any(h not in head for h in required) or len(set(head))!=len(head):
        raise ValueError('Unexpected sheet header')
    return [dict(zip(head,row)) for row in rows[1:] if any(v != '' for v in row)]


def payload_items(source,payload):
    if source == 'education-opportunity-research':
        if payload.get('envelope_version')!='cr-edu-1' or payload.get('profile_id')!=PROFILE_ID:
            raise ValueError('Legacy or unknown education envelope: review manually (do not import)')
        return payload['items']
    if source != 'job-listing-research': raise ValueError('Unknown handoff source')
    # Structured job blocks mapped to a JSON array; never guess fields from prose.
    # Each block is converted on its own so one malformed listing cannot reject the batch.
    if not isinstance(payload, list): raise ValueError('Job handoff must be a JSON array of listings')
    return [_job_item(j) for j in payload]


REQUIRED_JOB_FIELDS = ('canonical_url', 'category', 'employer', 'title', 'status')


def _job_item(j):
    if not isinstance(j, dict):
        return {'invalid': 'listing is not a JSON object'}
    missing = [k for k in REQUIRED_JOB_FIELDS if not j.get(k)]
    if missing:
        return {'invalid': 'missing required field(s): ' + ', '.join(missing), 'title': j.get('title')}
    return {'identity':{'canonical_url':j['canonical_url'],'source_id':j.get('listing_id'),
                        'provider_ref':j.get('employer_req_no'),'cohort':j.get('cohort')},
            'dedupe':j.get('dedupe'),'opportunity':{
                'Type':j['category'],'Provider / Company':j['employer'],'Title':j['title'],
                'Country / City':j.get('location',''),'Remote country scope':j.get('remote_scope',''),
                'Visa sponsorship':j.get('visa_sponsorship',''),'Experience':j.get('experience_required',''),
                'Status':j['status'],'Deadline':j.get('deadline',''),'Verified at':j.get('checked_at',''),
                'Evidence / notes':'; '.join(filter(None,[j.get('evidence',''),j.get('notes','')])),
                'Found by':'job-listing-research'},
            'match':{'Eligibility':j.get('eligibility','unverified')}}


def score(x):
    return int(x) if re.fullmatch(r'(?:[0-9]{1,2}|100)',str(x)) else ''


def plan(source,payload,snapshot,known,alias_store=None):
    out = {'Opportunities':[],'Matches':[],'Scan Logs':[],'Review':[], 'Log columns':LOG}
    wrapper=payload if isinstance(payload,dict) else {}
    if source=='job-listing-research' and isinstance(payload,dict):
        if payload.get('profile_id')!=PROFILE_ID:
            out['Review'].append({'reason':'Wrong or missing profile'}); return out
        payload=payload.get('items',[])
    idx=Index(); existing={}; titles={}; historical_ids=set()
    def mark(title,provider,status):
        if title_key(title):
            titles.setdefault(title_key(title),set()).add((norm(provider),status))
    for r in known:
        mark(r['title'],r.get('provider'),r['status'])
        for alias in r.get('aliases',[]): mark(alias,r.get('provider'),r['status'])
    for tab, title_col, provider_col in [('History','Opportunity','Company / Provider'),('Applications','Title','Company / Provider'),('Watchlist','Program / Company','Provider')]:
        for r in rowmap(snapshot.get(tab,[]),(title_col,provider_col)):
            mark(r.get(title_col),r.get(provider_col),tab)
            if r.get('Official URL') and r.get(provider_col):
                try: idx.add(identity(r[provider_col],r['Official URL']),tab)
                except ValueError: pass
            if r.get('External ID'):
                historical_ids.update(norm(x) for x in str(r['External ID']).split('/') if norm(x))
    for r in rowmap(snapshot.get('Opportunities',[]),OP):
        key=r.get('Opportunity ID','')
        if key: existing[key]=r
        try:
            bits=json.loads(r.get('Evidence / notes','').rsplit('\nCR_IDENTITY=',1)[1])
            idx.add(identity(r['Provider / Company'],**bits),key)
        except (ValueError,IndexError,KeyError,TypeError):
            mark(r.get('Title'),r.get('Provider / Company'),'existing legacy row')
            if r.get('Source URL'):
                try: idx.add(identity(r['Provider / Company'],r['Source URL']),key or 'existing legacy row')
                except ValueError: pass
    live_ids=set(existing)
    matches={(r.get('Opportunity ID'),r.get('Profile ID')) for r in rowmap(snapshot.get('Matches',[]),MATCH)}
    try: items=payload_items(source,payload)
    except (ValueError,KeyError,TypeError) as exc:
        out['Review'].append({'reason':str(exc)}); return out
    for item in items:
        if isinstance(item, dict) and 'invalid' in item:
            out['Review'].append({'title':item.get('title'),'reason':item['invalid']}); continue
        try:
            op=dict(item['opportunity']); mt=dict(item.get('match') or {}); b=item['identity']
            if mt.get('Profile ID') not in (None,'',PROFILE_ID): raise ValueError('Wrong profile')
            if not op.get('Title') or not op.get('Type'): raise ValueError('Missing title or type')
            ident=identity(op.get('Provider / Company'),b['canonical_url'],b.get('source_id'),b.get('provider_ref'),b.get('cohort'))
        except (ValueError,KeyError,TypeError,AttributeError):
            out['Review'].append({'reason':'missing/invalid mandatory identity, type or profile'}); continue
        reasons={s for provider,s in titles.get(title_key(op.get('Title')),()) if not provider or provider==ident.provider}
        aliases=idx.find(ident)
        if alias_store is not None:
            aliases.update(alias_store.find(ident.aliases()))
        # Missing cohort may describe the same edition; don't silently merge or mint a second ID.
        if ident.cohort and not aliases:
            no_cohort=Identity(ident.provider,ident.url,ident.source,ident.requisition,'')
            if idx.find(no_cohort) or (alias_store is not None and alias_store.find(no_cohort.aliases())):
                reasons.add('possible existing edition without cohort; verify before assigning an ID')
        elif not ident.cohort and not aliases:
            if idx.has_edition(ident):
                reasons.add('candidate has no cohort but a known edition exists; verify before assigning an ID')
        if ident.source in historical_ids or ident.requisition in historical_ids: reasons.add('historical external ID (manual reconciliation)')
        # Membership tests per alias: `set - dict.keys()` would iterate over every existing row.
        old_ids={a for a in aliases if a in existing} | ({ident.id} if ident.id in existing else set())
        reasons.update(a for a in aliases if a not in existing)
        if len(old_ids)>1: reasons.add('identity collides with multiple existing rows')
        if (alias_store is not None and not reasons and len(old_ids)==1 and old_ids <= live_ids
                and item.get('dedupe') in ('new','in_history','in_applications','previously_reported','ongoing','status_changed')):
            if not alias_store.remember(ident.aliases(),next(iter(old_ids))):
                reasons.add('persistent alias conflict; no rebinding performed')
        if item.get('dedupe')!='new': reasons.add('upstream: '+str(item.get('dedupe') or 'unknown'))
        if reasons:
            out['Review'].append({'title':op.get('Title'),'reason':sorted(reasons)}); continue
        if norm(op.get('Status')) not in {'open','apply now','start anytime','opens later','expected'}:
            out['Review'].append({'title':op.get('Title'),'reason':'opening not verified'}); continue
        eligibility=norm(mt.get('Eligibility'))
        if eligibility.startswith(('not eligible','ineligible','uygun değil')):
            out['Review'].append({'title':op.get('Title'),'reason':'not eligible'}); continue
        key=next(iter(old_ids),ident.id)
        if key not in existing:
            op['Opportunity ID']=key; op['Source URL']=ident.url
            if source=='education-opportunity-research' and re.search(r'enroll|student|öğrenci',norm(op.get('Diploma'))):
                op['Evidence / notes']='; '.join(filter(None,[op.get('Evidence / notes'),'Eligibility condition (verify): '+op['Diploma']]))
                op['Diploma']='not stated'
            bits={'url':ident.url,'source':ident.source,'requisition':ident.requisition,'cohort':ident.cohort}
            op['Evidence / notes']=(op.get('Evidence / notes') or '')+'\nCR_IDENTITY='+json.dumps(bits,separators=(',',':'))
            out['Opportunities'].append([op.get(k) if op.get(k) is not None else '' for k in OP]); existing[key]=op; idx.add(ident,key)
        if (key,PROFILE_ID) not in matches:
            mt['Opportunity ID']=key; mt['Profile ID']=PROFILE_ID
            if not mt.get('Eligibility'): mt['Eligibility']='unverified'
            mt['Notification status']='withheld: review required' if eligibility=='eligible' else 'pending review: eligibility unverified'
            for k in ('Job fit /100','ATS estimate /100','Learning fit /100'):
                raw=mt.get(k,''); mt[k]=score(raw)
                if raw not in ('',None) and mt[k]=='': mt['Matched evidence']=(mt.get('Matched evidence') or '')+f'; {k} not rankable: {raw}'
            out['Matches'].append([mt.get(k) if mt.get(k) is not None else '' for k in MATCH]); matches.add((key,PROFILE_ID))
    log=wrapper.get('scan_log')
    if isinstance(log,dict) and log.get('Run ID'):
        run=log['Run ID']
        if wrapper.get('run_id') not in (None,run):
            out['Review'].append({'reason':'scan log run ID does not match envelope'})
        elif run not in {r.get('Run ID') for r in rowmap(snapshot.get('Scan Logs',[]),LOG)}:
            safe=log | {'Notification status':'NOT_SENT'}
            out['Scan Logs'].append([safe.get(k) if safe.get(k) is not None else '' for k in LOG])
    return out


def live_snapshot():
    from .career_sheets import RadarSheets, transport
    radar=RadarSheets(transport())
    return {tab:radar.read(tab,'A1:'+last) for tab,last in RANGES.items()}


def summary(result):
    return {'opportunities': len(result['Opportunities']), 'matches': len(result['Matches']),
            'scan_logs': len(result['Scan Logs']), 'review': len(result['Review'])}


def main():
    from . import logs
    logs.configure()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',choices=['job-listing-research','education-opportunity-research'])
    p.add_argument('handoff',type=Path); p.add_argument('known',type=Path,help='Current reviewed known-status index (JSON)')
    p.add_argument('--snapshot',type=Path,help='Optional offline fixture; default is live Sheets read')
    a=p.parse_args()
    def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))
    handoff=load(a.handoff)
    run_id=handoff.get('run_id') if isinstance(handoff,dict) else None
    items=handoff.get('items',[]) if isinstance(handoff,dict) else handoff
    logs.event('plan.start',source=a.source,run_id=run_id,input_items=len(items) if isinstance(items,list) else None,
               snapshot='offline' if a.snapshot else 'live')
    with logs.timer() as t:
        if a.snapshot:
            result=plan(a.source,handoff,load(a.snapshot),load(a.known))
        else:
            snapshot=live_snapshot()
            from .pg_store import open_store
            with open_store(Path(__file__).resolve().parents[1] / 'opportunity_aliases.sqlite3') as store, store.transaction():
                result=plan(a.source,handoff,snapshot,load(a.known),store)
    logs.event('plan.done',run_id=run_id,duration_ms=t.ms,**summary(result))
    print(json.dumps(result,ensure_ascii=True,allow_nan=False,indent=2))

if __name__=='__main__': main()
