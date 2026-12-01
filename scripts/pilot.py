"""Bounded, manual source-quality pilot. No publication, arbitrary URL crawl or scheduler."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import ipaddress
import json
import os
from contextlib import contextmanager
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    'we-work-remotely': ('https://weworkremotely.com/remote-jobs.rss', 60),
    'remote-ok': ('https://remoteok.com/api', 60),
    'jobicy': ('https://jobicy.com/api/jobs?count=20', 60),
    'himalayas': ('https://himalayas.app/jobs/api?limit=20', 1440),
    'arbeitnow': ('https://www.arbeitnow.com/api/job-board-api', 60),
}
# Non-provider-specific values above are conservative local repeat guards, not asserted allowances.
NOW = lambda: datetime.now(timezone.utc)


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []; self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'): self.hidden += 1
    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.hidden: self.hidden -= 1
    def handle_data(self, value):
        if not self.hidden: self.parts.append(value)


def plain(value):
    p = TextOnly(); p.feed(str(value or ''))
    return re.sub(r'\s+', ' ', ' '.join(p.parts)).strip()


def safe_link(value):
    try:
        u = urllib.parse.urlsplit(value or '')
        host = (u.hostname or '').lower()
        if u.scheme not in ('https', 'http') or not host or u.username or u.password: return False
        if host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')): return False
        if '.' not in host and ':' not in host: return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return True  # Syntax only; fetching would ALSO require DNS + every-redirect validation.
    except (ValueError, TypeError): return False


def date_assertion(raw, meaning, observation, field):
    base = dict(raw_value=raw, value=None, precision='unknown', meaning=meaning,
                source_observation_id=observation, field=field)
    if raw is None or raw == '' or isinstance(raw, bool): return base
    try:
        if isinstance(raw, (int, float)):
            dt = datetime.fromtimestamp(raw, timezone.utc)
        elif re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(raw)):
            datetime.strptime(raw, '%Y-%m-%d')
            return dict(base, value=raw, precision='date')
        else:
            try: dt = datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
            except ValueError: dt = parsedate_to_datetime(str(raw))
            if dt.tzinfo is None: return base  # Never invent timezone.
        return dict(base, value=dt.isoformat(), precision='timestamp')
    except (ValueError, TypeError, OverflowError, OSError): return base


def is_future(assertion, now):
    if assertion['precision'] == 'timestamp':
        return datetime.fromisoformat(assertion['value']) > now + timedelta(minutes=5)
    if assertion['precision'] == 'date':
        return assertion['value'] > (now + timedelta(hours=14)).date().isoformat()
    return False


def choose_display(assertions, first_seen, now):
    valid = [a for a in assertions if a['value'] and not is_future(a, now)]
    for meaning in ('employer_original', 'source_published'):
        group = [a for a in valid if a['meaning'] == meaning]
        if group:
            # A single-observation pilot; unresolved conflicting claims do not use this selector.
            a = group[0]
            return {'basis': meaning, 'value': a['value'], 'precision': a['precision']}
    return {'basis': 'first_seen', 'value': first_seen, 'precision': 'timestamp'}


def remote_screen(text, claimed):
    t = text.lower()
    # Remove explicit negation only for these expressions, without erasing unrelated attendance text.
    t = re.sub(r'\b(?:not|no)\s+(?:a\s+)?hybrid\s+(?:role|position|work|working|model)\b', '', t)
    attendance = bool(re.search(
        r'\bhybrid (?:work(?:ing)?|role|position|model|schedule)\b|'
        r'\b(?:two|three|four|five|[2-5]) days? (?:a |per |each )?week (?:in|at) (?:the )?office\b|'
        r'\bin[- ]office (?:attendance|days|requirement)\b', t))
    explicit = bool(re.search(r'\b(?:fully|100%|entirely) remote\b|\bremote (?:role|position|work)\b|\bwork from home\b', t))
    if attendance: return 'unknown', ['ATTENDANCE_CONFLICT']
    if claimed or explicit: return 'fully_remote', []
    return 'unknown', ['REMOTE_EVIDENCE_MISSING']


COUNTRIES = {'india': 'IN', 'united states': 'US', 'usa': 'US', 'us': 'US',
             'united kingdom': 'GB', 'uk': 'GB', 'germany': 'DE', 'canada': 'CA',
             'australia': 'AU', 'singapore': 'SG', 'united arab emirates': 'AE',
             'france': 'FR', 'brazil': 'BR', 'netherlands': 'NL', 'spain': 'ES'}


def residence(raw, source):
    values = raw if isinstance(raw, list) else [str(raw or '')]
    values = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    # Blank/Anywhere can be a provider default, so it remains unknown in the pilot.
    places = []
    for value in values:
        code = COUNTRIES.get(value.casefold())
        if code: places.append({'kind': 'country', 'country_code': code, 'label': value})
    if len(places) == len(values) and places:
        unique = {x['country_code']: x for x in places}
        return {'scope': 'country_restricted' if len(unique) == 1 else 'international_restricted',
                'allowed_locations': list(unique.values()), 'excluded_locations': None,
                'assessment': 'source_claim_only'}
    return {'scope': 'unknown', 'allowed_locations': None, 'excluded_locations': None,
            'assessment': 'unparsed_or_unspecified'}


def source_rows(source, body):
    if source == 'we-work-remotely':
        if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper(): raise ValueError('XML DTD not allowed')
        root = ET.fromstring(body)
        if root.tag != 'rss': raise ValueError('Expected RSS document')
        return [{e.tag: e.text or '' for e in item} for item in root.findall('./channel/item')], False
    data = json.loads(body)  # Parse raw JSON; never HTML-unescape before parsing.
    if source == 'remote-ok':
        if not isinstance(data, list): raise ValueError('Expected Remote OK array')
        return [j for j in data if isinstance(j, dict) and j.get('id') is not None], False
    if not isinstance(data, dict) or data.get('success') is False: raise ValueError('API error or invalid root')
    key = 'data' if source == 'arbeitnow' else 'jobs'
    if not isinstance(data.get(key), list): raise ValueError('Missing jobs array')
    more = bool(data.get('nextCursor') or data.get('hasMore') or data.get('links', {}).get('next'))
    return data[key], more


def normalize(source, j, now, old=None):
    old = old or {}
    title = company = location = url = apply = external = ''
    desc = ''; dates = []; expiry = None; claimed = source != 'arbeitnow'
    if source == 'we-work-remotely':
        full = plain(j.get('title')); company, sep, title = full.partition(':')
        if not sep: title, company = full, ''
        external = j.get('guid') or j.get('link'); url = j.get('link'); apply = url
        location = j.get('region') or j.get('country') or ''; desc = j.get('description')
        dates = [('pubDate', j.get('pubDate'), 'source_published')]; expiry = j.get('expires_at')
    elif source == 'remote-ok':
        external = j.get('id'); title = j.get('position'); company = j.get('company')
        location = j.get('location'); url = j.get('url'); apply = url; desc = j.get('description')
        dates = [('date', j.get('date'), 'unknown')]
    elif source == 'jobicy':
        external = j.get('id'); title = j.get('jobTitle'); company = j.get('companyName')
        location = j.get('jobGeo'); url = j.get('url'); apply = url; desc = j.get('jobDescription')
        dates = [('pubDate', j.get('pubDate'), 'source_published')]
    elif source == 'himalayas':
        external = j.get('guid'); title = j.get('title'); company = j.get('companyName')
        location = j.get('locationRestrictions'); url = j.get('guid'); apply = j.get('applicationLink')
        desc = j.get('description'); expiry = j.get('expiryDate')
        dates = [('pubDate', j.get('pubDate'), 'source_updated')]
    elif source == 'arbeitnow':
        external = j.get('slug'); title = j.get('title'); company = j.get('company_name')
        location = j.get('location'); url = j.get('url'); apply = url; desc = j.get('description')
        claimed = j.get('remote') is True; dates = [('created_at', j.get('created_at'), 'unknown')]
    if not external or not title or not url: raise ValueError('Required source identity/title/url missing')
    key = source + ':' + str(external)
    assertions = [date_assertion(value, meaning, key, field) for field, value, meaning in dates]
    first = old.get('first_seen_at', now.isoformat())
    desc_text = plain(desc)
    workplace, reasons = remote_screen(desc_text, claimed)
    reasons += ['IDENTITY_UNVERIFIED', 'RECHECK_NEEDED']
    if not safe_link(apply) or not safe_link(url): reasons.append('APPLICATION_LINK_INVALID')
    if any(is_future(a, now) for a in assertions): reasons.append('FUTURE_DATE')
    exp = date_assertion(expiry, 'unknown', key, 'expiry')
    expired = exp['precision'] == 'timestamp' and datetime.fromisoformat(exp['value']) <= now
    if expired: reasons.append('EXPIRED')
    if source == 'arbeitnow' and not claimed: reasons.append('REMOTE_FLAG_NOT_TRUE')
    decision = 'exclude' if expired or 'REMOTE_FLAG_NOT_TRUE' in reasons else 'hold'
    digest = hashlib.sha256(desc_text.encode()).hexdigest()
    display = choose_display(assertions, first, now)
    if display['basis'] == 'first_seen': reasons.append('POSTING_DATE_UNKNOWN')
    observation = {'id': key, 'source_id': source, 'external_job_id': str(external),
                   'canonical_source_url': url, 'application_url': apply,
                   'first_seen_at': first, 'last_seen_at': now.isoformat(),
                   'date_assertions': assertions, 'policy_ref': {'source_id': source, 'review_version': '2026-10-28'},
                   'description_sha256': digest}
    return {'id': hashlib.sha256(key.encode()).hexdigest()[:24], 'observation_key': key,
            'title': plain(title), 'employer': {'name': plain(company), 'verification': 'unverified'},
            'workplace': {'type': workplace, 'assessment': 'source_claim_screen_only'},
            'eligibility': {'residence': residence(location, source), 'source_location': location,
                            'timezone_requirements_raw': j.get('timezoneRestrictions'), 'assessment': 'not_verified'},
            'dates': {'original_posted': None, 'selected_display': display, 'first_seen_at': first,
                      'last_seen_at': now.isoformat(), 'last_verified_at': None},
            'availability': {'status': 'unknown', 'source_expiry': exp if expiry else None},
            'publication': {'decision': decision, 'reason_codes': sorted(set(reasons))},
            'source_observations': [observation],
            'content_changed': bool(old and old.get('description_sha256') != digest)}


def duplicate_candidates(records):
    groups = defaultdict(list)
    for r in records:
        company = re.sub(r'\W+', ' ', r['employer']['name'].casefold()).strip()
        title = re.sub(r'\W+', ' ', r['title'].casefold()).strip()
        if company and title: groups[(company, title)].append(r['observation_key'])
    return [{'observations': sorted(set(v)), 'decision': 'review_only', 'reason': 'same_normalized_employer_title'}
            for v in groups.values() if len(set(v)) > 1]


def closure_decision(signal):
    return {'documented_closed': 'closed', 'documented_active': 'open'}.get(signal, 'unknown')


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            raise ValueError('Unexpected cross-host feed redirect')
        if urllib.parse.urlsplit(newurl).scheme != 'https': raise ValueError('Non-HTTPS redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'JobNomi-SourcePilot/0.1', 'Accept': '*/*'})
    with urllib.request.build_opener(SameHostRedirect).open(req, timeout=30) as response:
        body = response.read(8_000_001)
        if len(body) > 8_000_000: raise ValueError('Response exceeds 8 MB budget')
        return body, {'http_status': response.status, 'content_type': response.headers.get('Content-Type'),
                      'response_date': response.headers.get('Date'), 'cache_control': response.headers.get('Cache-Control'),
                      'etag': response.headers.get('ETag'), 'bytes': len(body)}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temp.replace(path)


def run(limit=20, sources=None, output=None):
    if not 1 <= limit <= 20: raise ValueError('Pilot limit must be 1..20 per source')
    cache = ROOT / '.cache/pilot-state.json'
    state = json.loads(cache.read_text(encoding='utf-8')) if cache.exists() else {'sources': {}, 'observations': {}}
    now = NOW(); records = []; runs = []; seen_keys = set()
    for source, (url, minutes) in SOURCES.items():
        if sources is not None and source not in sources: continue
        item = {'source_id': source, 'url': url, 'started_at': NOW().isoformat(), 'collection_scope': 'one_page_bounded_sample'}
        prior = state['sources'].get(source, {})
        if prior.get('next_attempt_at') and NOW() < datetime.fromisoformat(prior['next_attempt_at']):
            item.update(status='skipped_cooldown', next_attempt_at=prior['next_attempt_at']); runs.append(item); continue
        state['sources'][source] = {'next_attempt_at': (NOW() + timedelta(minutes=minutes)).isoformat()}
        save_json(cache, state)  # A failed attempt also respects the repeat guard.
        try:
            body, meta = fetch(url); item.update(meta)
            rows, more = source_rows(source, body)
            # Inspect remote-marked Arbeitnow rows first, retaining nonremote rows only if room remains.
            if source == 'arbeitnow': rows = sorted(rows, key=lambda j: j.get('remote') is not True)
            item.update(status='ok', received_records=len(rows), sample_records=min(limit, len(rows)),
                        upstream_more_pages=more, complete_inventory=False)
            for j in rows[:limit]:
                preliminary = normalize(source, j, now)
                key = preliminary['observation_key']
                if key in seen_keys:
                    item['duplicate_observations_skipped'] = item.get('duplicate_observations_skipped', 0) + 1
                    continue
                seen_keys.add(key)
                old = state['observations'].get(key)
                record = normalize(source, j, now, old) if old else preliminary
                records.append(record)
                state['observations'][key] = {'first_seen_at': record['dates']['first_seen_at'],
                    'description_sha256': record['source_observations'][0]['description_sha256']}
        except urllib.error.HTTPError as exc:
            item.update(status='http_error', http_status=exc.code)
            retry = exc.headers.get('Retry-After')
            if retry:
                item['retry_after'] = retry
                try:
                    until = NOW() + timedelta(seconds=int(retry)) if retry.isdigit() else parsedate_to_datetime(retry)
                    guard = datetime.fromisoformat(state['sources'][source]['next_attempt_at'])
                    state['sources'][source]['next_attempt_at'] = max(guard, until).isoformat()
                except (ValueError, TypeError): pass
        except Exception as exc:
            item.update(status='error', error=f'{type(exc).__name__}: {exc}')
        runs.append(item); save_json(cache, state)
        print(source + ': ' + item['status'], flush=True)
    report = {'portal_name': 'JobNomi', 'pilot_version': '0.1', 'started_at': now.isoformat(),
              'scope': 'Manual screening sample; no live publication or employer verification. Descriptions processed in memory only.',
              'sources': runs, 'records': records, 'duplicate_candidates': duplicate_candidates(records),
              'summary': {'records': len(records), 'original_dates_verified': 0,
                  'date_basis': dict(Counter(r['dates']['selected_display']['basis'] for r in records)),
                  'decisions': dict(Counter(r['publication']['decision'] for r in records)),
                  'reasons': dict(Counter(x for r in records for x in r['publication']['reason_codes']))}}
    out = Path(output) if output else ROOT / 'docs/pilot' / (now.strftime('run-%Y%m%dT%H%M%SZ') + '.json')
    save_json(out, report); print(str(out)); print(json.dumps(report['summary']))
    return report


@contextmanager
def collector_lock():
    # Windows and POSIX exclusive create. A crash leaves an explicit lock for operator inspection.
    lock = ROOT / '.cache/collector.lock'
    lock.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.write(descriptor, str(os.getpid()).encode())
        yield
    finally:
        os.close(descriptor)
        lock.unlink()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=20)
    parser.add_argument('--sources', nargs='+', choices=list(SOURCES))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    with collector_lock(): run(args.limit, args.sources, args.output)
