"""Optional, cached free sources. No enrichment request is on the HTTP response path.

Wikidata structured facts are CC0. Portnet is Fintraffic CC BY 4.0. Failed or
ambiguous matches remain unknown; names are never used as vessel identifiers.
"""
import asyncio
from contextvars import ContextVar
import json
import logging
import math
import re
import time
from datetime import datetime, timezone
from .facts import imo, text, radio_mid
from .destinations import parse as parse_destination
from .destination_terms import describe as describe_destination, PORT_REFERENCES
from .port_reference import lookup as reference_port, COUNTRIES as REFERENCE_COUNTRIES
from .model import HARBORS, epoch, iso, mmsi

log = logging.getLogger('port_of_call.enrichment')
WIKI = 'https://www.wikidata.org/w/api.php'
CACHE_VERSION = 'v2:'  # Country-aware records must not reuse older 30-day payloads.
HEADERS = {'User-Agent': 'PortOfCall/0.1 (https://github.com/nikokoren/port_of_call)',
           'Digitraffic-User': 'PortOfCall/0.1', 'Accept-Encoding': 'gzip'}
PORT_CODES = {'helsinki': 'FIHEL', 'turku': 'FITKU', 'rauma': 'FIRAU', 'rotterdam': 'NLRTM',
              'antwerp': 'BEANR', 'hamburg': 'DEHAM', 'bremerhaven': 'DEBRV', 'felixstowe': 'GBFXT',
              'southampton': 'GBSOU', 'los-angeles-long-beach': 'USLAX', 'new-york-new-jersey': 'USNYC',
              'savannah': 'USSAV', 'houston': 'USHOU', 'seattle': 'USSEA', 'charleston': 'USCHS',
              'singapore': 'SGSIN', 'amsterdam': 'NLAMS', 'rostock': 'DERSK', 'san-francisco': 'USSFO',
              'shanghai-yangshan': 'CNSHA', 'busan-new-port': 'KRPUS'}
# These factual aliases are deliberately small and exact. Composite harbor areas
# do not imply that both component ports share a UN/LOCODE.
LOCAL_COUNTRIES = {code[:2]: HARBORS[key]['country'] for key, code in PORT_CODES.items()}
# As a destination, a catalog harbor is named by its port, not its map area
# ("To Seattle", not "To Seattle — Elliott Bay").
PORT_NAMES = {'USSEA': 'Seattle', 'USHOU': 'Houston', 'USNYC': 'New York', 'GBFXT': 'Felixstowe'}
LOCAL_PORTS = {code: dict(code=code, name=PORT_NAMES.get(code, HARBORS[key]['name']), country=HARBORS[key]['country'], position=HARBORS[key]['center'])
               for key, code in PORT_CODES.items() if key not in ('shanghai-yangshan', 'busan-new-port')}
LOCAL_PORTS['GBHRW'] = dict(code='GBHRW', name='Harwich', country=HARBORS['felixstowe']['country'])
LOCAL_PORTS.update(USLAX=dict(code='USLAX', name='Los Angeles', country=LOCAL_COUNTRIES['US'], position=[-118.25, 33.74]),
                   USLGB=dict(code='USLGB', name='Long Beach', country=LOCAL_COUNTRIES['US'], position=[-118.21, 33.75]))
# Reviewed exact CC0 reference: Q1792 explicitly has UN/LOCODE PLGDN.
# City-level name/country only; no guessed destination coordinates are supplied.
LOCAL_PORTS['PLGDN'] = dict(code='PLGDN', name='Gdańsk', country='Poland',
    source='Reviewed Wikidata port reference', url='https://www.wikidata.org/wiki/Q1792',
    license='https://creativecommons.org/publicdomain/zero/1.0/')
LOCAL_COUNTRIES['PL'] = 'Poland'
LOCAL_PORTS['LVMRX'] = dict(code='LVMRX', name='Mērsrags', country='Latvia',
    source='UNECE UN/LOCODE', url='https://service.unece.org/trade/locode/lv.htm')
LOCAL_COUNTRIES['LV'] = 'Latvia'
# Both the town and its port have this code. The port entity verifies the alias.
LOCAL_PORTS['GBIMM'] = dict(code='GBIMM', name='Immingham', country=LOCAL_COUNTRIES['GB'],
    source='Reviewed Wikidata port reference', url='https://www.wikidata.org/wiki/Q6005218',
    license='https://creativecommons.org/publicdomain/zero/1.0/')

for _code, (_name, _country, _qid) in PORT_REFERENCES.items():
    LOCAL_PORTS[_code] = dict(code=_code, name=_name, country=_country,
        source='Reviewed Wikidata port reference', url='https://www.wikidata.org/wiki/'+_qid,
        license='https://creativecommons.org/publicdomain/zero/1.0/')


def port_key(raw):
    """Compact UN/LOCODE named by an AIS destination or port-call field, or None."""
    return parse_destination(raw)['code'] if isinstance(raw, str) else None


def locode_id(key):
    # Wikidata stores UN/LOCODE (P1937) with a space: "GB IMM". AIS crews type
    # either form; port_key normalizes to "GBIMM" for display and local data.
    return key[:2]+' '+key[2:]


def usable_destination_name(name):
    return bool(name) and not re.search(r'\b(airport|airfield|aerodrome|air base)\b', name, re.I)


def cached(store, key, now):
    hit = store.reference(CACHE_VERSION+key, now)
    if not key.startswith('port:') or (hit and hit[1] and usable_destination_name(hit[1].get('name'))): return hit
    # Reconsider old coordinate-required misses without discarding ship caches.
    return store.reference(CACHE_VERSION+'port-name-misses-v1:'+key, now)


def save_cache(store, key, payload, now, ttl):
    if key.startswith(('ship:', 'ship_mmsi:')) and payload is not None:
        payload = {**payload, 'story_version': 1}
    prefix = 'port-name-misses-v1:' if key.startswith('port:') and payload is None else ''
    store.save_reference(CACHE_VERSION+prefix+key, payload, now, ttl)


class EnrichmentBudgetExhausted(ValueError):
    pass



def resolve_port(store, raw, now):
    if not raw or describe_destination(raw): return None
    key = port_key(raw)
    local = LOCAL_PORTS.get(key) if key else None
    if local: return {**local, 'source': local.get('source','Reviewed harbor catalog')}
    hit = cached(store, 'port:'+locode_id(key), now) if key else None
    if hit and hit[1]:
        result = dict(hit[1])
        result['country'] = result.get('country') or country_name(store, key[:2], now)
        return result
    result = reference_port(key) if key else None
    if result: result['country'] = country_name(store, key[:2], now) or result.get('country')
    return result


def enrich_card(store, port, focus, now, *, calls=None):
    destination = focus.get('destination')
    focus['destination_term'] = describe_destination(destination['value']) if destination else None
    focus['destination_port'] = resolve_port(store, destination['value'], now) if destination else None
    hit = cached(store, 'ship:'+focus['imo'], now) if focus.get('imo') else cached(store, 'ship_mmsi:'+focus['mmsi'], now)
    if hit and hit[1]: focus['enrichment'] = {**hit[1], 'fetched_at': iso(hit[0])}
    mid = radio_mid(focus['mmsi'])
    allocation = cached(store, 'mid:'+mid, now) if mid else None
    if allocation and allocation[1] and allocation[1].get('code'):
        focus['flag'] = dict(value=country_name(store, allocation[1]['code'], now) or allocation[1]['name'], code=allocation[1].get('code'),
                             label='Flag (AIS)', inferred=True, method='mmsi_mid',
                             source='Wikidata / ITU MID assignment', url=allocation[1]['url'],
                             fetched_at=iso(allocation[0]))
    if focus.get('enrichment'):
        registry = focus['enrichment'].get('registry_country')
        if registry:
            focus['registry_country'] = registry
            if not focus.get('flag'):
                focus['flag'] = dict(value=registry['value'], label='Registry (Wikidata)',
                                     inferred=False, method='registry_reference', **{k:v for k,v in registry.items() if k!='value'})
        focus['built_in'] = focus['enrichment'].get('built_in')
    code = PORT_CODES.get(port['id'])
    observed = epoch(focus['reported_at'])
    for ts, call in store.recent_calls(now) if calls is None else calls:
        if call['port'] != code: continue
        if focus.get('imo') and call.get('imo') and focus['imo'] != call['imo']: continue
        if not ((focus.get('imo') and focus['imo'] == call.get('imo')) or focus['mmsi'] == call.get('mmsi')): continue
        if not call.get('ata') or not 0 <= observed-call['ata'] < 7*86400: continue
        if call.get('atd') and call['atd'] <= observed: continue
        # Use an actual current visit record; never turn a planned or old call into origin.
        nationality = call.get('nationality')
        focus['flag_reported_country_code'] = nationality
        nation_name = country_name(store, nationality, now)
        if nation_name:
            focus['flag'] = dict(value=nation_name, code=nationality, label='Reported flag',
                                 inferred=False, method='portnet_nationality', source='Fintraffic / Digitraffic Portnet',
                                 reported_at=iso(ts), url='https://www.digitraffic.fi/en/marine-traffic/')
        previous = call.get('previous')
        if previous:
            resolved = resolve_port(store, previous, now)
            focus['origin'] = dict(value=resolved['name'] if resolved else previous, code=previous,
                                   country=resolved.get('country') if resolved else country_name(store, previous[:2], now),
                                   source='Fintraffic / Digitraffic Portnet', reported_at=iso(ts),
                                   url='https://www.digitraffic.fi/en/marine-traffic/',
                                   license='https://creativecommons.org/licenses/by/4.0/')
        break


def country_name(store, code, now):
    if not isinstance(code, str) or not re.fullmatch(r'[A-Z]{2}', code): return None
    if code in LOCAL_COUNTRIES: return LOCAL_COUNTRIES[code]
    hit = cached(store, 'country:'+code, now)
    return hit[1]['name'] if hit and hit[1] else REFERENCE_COUNTRIES.get(code)


def current_values(entity, prop, now):
    """Current reference roles: reject ended, future and ambiguous dated claims."""
    values = []
    for claim in entity.get('claims', {}).get(prop, []):
        if claim.get('rank') == 'deprecated': continue
        qualifiers = claim.get('qualifiers', {})
        if 'P582' in qualifiers: continue
        if 'P580' in qualifiers:
            try:
                starts = [q['datavalue']['value'] for q in qualifiers['P580']]
                if not starts or any(v.get('precision', 0)<11 or epoch(v['time'].lstrip('+'))>now for v in starts): continue
            except (KeyError, TypeError, ValueError): continue
        snak = claim.get('mainsnak', {})
        if snak.get('snaktype') == 'value' and 'datavalue' in snak:
            values.append((claim.get('rank')=='preferred', snak['datavalue']['value']))
    preferred = [v for rank, v in values if rank]
    return preferred or [v for _, v in values]


def single_ref(entity, prop, now):
    vals = current_values(entity, prop, now)
    ids = list(dict.fromkeys(v['id'] for v in vals if isinstance(v, dict) and re.fullmatch(r'Q\d+', v.get('id', ''))))
    return ids[0] if len(ids)==1 else None


def claim_values(entity, prop):
    values = []
    for claim in entity.get('claims', {}).get(prop, []):
        # Ended roles and deprecated statements must not look like current operators.
        if claim.get('rank') == 'deprecated' or 'P582' in claim.get('qualifiers', {}): continue
        snak = claim.get('mainsnak', {})
        if snak.get('snaktype') == 'value' and 'datavalue' in snak: values.append(snak['datavalue']['value'])
    return values


def label(entity):
    return text(entity.get('labels', {}).get('en', {}).get('value'))


def past_value(entity, prop, now):
    """Only explicitly ended reference facts, most recent first."""
    year = datetime.fromtimestamp(now, timezone.utc).year
    ended = []
    for claim in entity.get('claims', {}).get(prop, []):
        if claim.get('rank') == 'deprecated': continue
        dates = claim.get('qualifiers', {}).get('P582', [])
        for date in dates:
            value = date.get('datavalue', {}).get('value', {})
            match = re.match(r'^\+(\d{4})-', value.get('time', ''))
            if match and value.get('precision',0)>=9 and int(match[1])<year:
                snak = claim.get('mainsnak', {})
                if snak.get('snaktype')=='value': ended.append((int(match[1]),snak.get('datavalue',{}).get('value')))
    return max(ended,key=lambda row:row[0])[1] if ended else None


def complete_ship(hit):
    return hit and (hit[1] is None or hit[1].get('story_version') == 1)


def notable_event(entity, now):
    """An ended event is still history; future planned participation is omitted."""
    choices=[]
    year=datetime.fromtimestamp(now,timezone.utc).year
    for claim in entity.get('claims',{}).get('P1344',[]):
        if claim.get('rank')=='deprecated':continue
        starts=claim.get('qualifiers',{}).get('P580',[])
        future=False
        for q in starts:
            date=q.get('datavalue',{}).get('value',{})
            match=re.match(r'^\+(\d{4})-',str(date.get('time','')))
            if not match or int(match[1])>year:future=True;break
            if int(match[1])==year:
                try:future=date.get('precision',0)<11 or epoch(date['time'].lstrip('+'))>now
                except (ValueError,TypeError):future=True
            if future:break
        if future:continue
        value=claim.get('mainsnak',{}).get('datavalue',{}).get('value',{})
        if isinstance(value,dict) and re.fullmatch(r'Q\d+',value.get('id','')):
            choices.append((claim.get('rank')=='preferred',value['id']))
    preferred=[qid for rank,qid in choices if rank]
    return (preferred or [qid for rank,qid in choices] or [None])[0]


class Enricher:
    def __init__(self, store, provider, *, clock=time.time):
        self.store, self.provider, self.clock = store, provider, clock
        self.queue = asyncio.Queue(maxsize=128)
        self.pending = set()
        self.prefetch_queue = asyncio.Queue(maxsize=32)
        self.speculative = set()
        self.wake = asyncio.Event()
        self.request_reserve = ContextVar("enrichment_request_reserve", default=0)
        self.last_prefetch_scan = None
        self.last_request = 0
        self.prefetched = json.loads(store.state('enrichment_prefetch_plans') or '{}')

    def remaining_budget(self):
        state = json.loads(self.store.state('wikidata_daily_budget') or '{}')
        day = datetime.fromtimestamp(self.clock(), timezone.utc).date().isoformat()
        used = state.get('count', 0) if state.get('day') == day else 0
        return max(0, 500-used)

    def _enqueue(self, kind, key, *, speculative=False):
        token = kind+':'+key
        hit = cached(self.store, token, self.clock())
        if (complete_ship(hit) if kind in ('ship','ship_mmsi') else hit): return False
        queue = self.prefetch_queue if speculative else self.queue
        if queue.full(): return False
        if token in self.pending:
            # Promote a candidate when its card is actually requested. The stale
            # low-priority entry will be skipped, not looked up a second time.
            if not speculative and token in self.speculative:
                self.speculative.discard(token)
                self.queue.put_nowait((kind, key)); self.wake.set()
                return True
            return False
        queue.put_nowait((kind, key)); self.pending.add(token)
        if speculative: self.speculative.add(token)
        self.wake.set()
        return True

    def enqueue(self, focus):
        if not focus: return
        keys = []
        mid = radio_mid(focus.get('mmsi'))
        if mid: keys.append(('mid', mid))
        if focus.get('imo'): keys.append(('ship', focus['imo']))
        elif mmsi(focus.get('mmsi')): keys.append(('ship_mmsi', focus['mmsi']))
        for raw in [focus.get('destination', {}).get('value') if focus.get('destination') else None,
                    focus.get('origin', {}).get('code') if focus.get('origin') else None]:
            if describe_destination(raw): continue
            code = port_key(raw)
            if code and not resolve_port(self.store, code, self.clock()): keys.append(('port', locode_id(code)))
        flag_code = focus.get('flag_reported_country_code') or (focus.get('flag', {}).get('code') if focus.get('flag') else None)
        if flag_code and flag_code not in LOCAL_COUNTRIES: keys.append(('country', flag_code))
        for kind, key in keys: self._enqueue(kind, key)

    def prefetch(self, port_id, imos, *, window=3600, limit=3, reserve=250):
        """A rolling three-ship shortlist per port/hour, below real screen work."""
        slot = int(self.clock()//window)
        old_slot, planned = self.prefetched.get(port_id, (None, []))
        planned = list(planned) if old_slot == slot else []
        if self.remaining_budget() <= reserve: return 0
        # A polling Durable Object can be evicted between alarms. Requeue the
        # saved shortlist, skipping completed/cached and already pending work.
        for number in planned: self._enqueue('ship', number, speculative=True)
        added = 0
        for number in imos:
            if len(planned) >= limit: break
            if number not in planned and self._enqueue('ship', number, speculative=True):
                planned.append(number); added += 1
        # Empty/cached/full-queue attempts must not consume the hourly allowance.
        if added:
            self.prefetched = {p: value for p, value in self.prefetched.items() if value[0] == slot}
            self.prefetched[port_id] = (slot, planned)
            self.store.state('enrichment_prefetch_plans', json.dumps(self.prefetched))
        return added

    def plan_prefetch(self, harbors=None):
        from .catalog import verified_harbors
        from .spotlight import lookups_worth_making
        now = self.clock()
        if self.last_prefetch_scan is not None and now-self.last_prefetch_scan < 60: return
        self.last_prefetch_scan = now
        if self.remaining_budget() <= 250: return
        for port in (harbors or verified_harbors(self.provider)).values():
            self.prefetch(port['id'], [])  # restore saved, unfinished work
            slot, planned = self.prefetched.get(port['id'], (None, []))
            if slot == int(now//3600) and len(planned) >= 3: continue
            self.prefetch(port['id'], lookups_worth_making(self.store, port,
                self.store.vessels(now, 3600, port['bbox']), now))

    def enqueue_ports(self, codes):
        # This also covers ordinary labels; the local reference needs no request.
        for code in codes:
            if not resolve_port(self.store, code, self.clock()):
                self._enqueue('port', locode_id(code))

    async def process_next(self, session):
        source, speculative = self.queue, False
        if source.empty():
            source, speculative = self.prefetch_queue, True
            while not source.empty():
                kind, key = source.get_nowait()
                token = kind+':'+key
                if token not in self.speculative:
                    source.task_done(); continue  # promoted or already processed
                self.speculative.discard(token)
                if self.remaining_budget() <= 250:
                    self.pending.discard(token); source.task_done(); continue
                break
            else: return False
        else: kind, key = source.get_nowait()
        try:
            reserve_token = self.request_reserve.set(250 if speculative else 0)
            try: await self.refresh(session, kind, key)
            finally: self.request_reserve.reset(reserve_token)
        finally:
            self.pending.discard(kind+':'+key)
            source.task_done()
        return True

    async def request(self, session, **params):
        # Hard, persisted shared budget. This API has no paid fallback or billing account.
        day = datetime.fromtimestamp(self.clock(), timezone.utc).strftime('%Y-%m-%d')
        budget_key = 'wikidata_daily_budget'
        state = json.loads(self.store.state(budget_key) or '{}')
        count = state.get('count', 0) if state.get('day') == day else 0
        if count >= 500-self.request_reserve.get():
            raise EnrichmentBudgetExhausted('Daily free enrichment budget or display reserve exhausted')
        await asyncio.sleep(max(0, 1-(time.monotonic()-self.last_request)))
        self.store.state(budget_key, json.dumps(dict(day=day, count=count+1)))
        self.last_request = time.monotonic()
        async with session.get(WIKI, params={'format': 'json', **params}, headers=HEADERS) as response:
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > 2_000_000: raise ValueError('Oversized enrichment')
            data = json.loads(body)
            if 'error' in data: raise ValueError('Enrichment API error')
            return data

    async def lookup(self, session, prop, identifier):
        data = await self.request(session, action='query', list='search', srsearch=f'haswbstatement:"{prop}={identifier}"',
                                  srnamespace=0, srlimit=4)
        hits = data.get('query', {}).get('search', [])
        if not hits or len(hits) > 3: return None
        ids = [h['title'] for h in hits if re.fullmatch(r'Q\d+', h.get('title', ''))]
        if not ids: return None
        entities = (await self.request(session, action='wbgetentities', ids='|'.join(ids), props='claims|labels', languages='en')).get('entities', {})
        def norm(value): return value.replace(' ', '') if isinstance(value, str) else value
        exact = [e for e in entities.values() if norm(identifier) in [norm(v) for v in claim_values(e, prop)]]
        return exact[0] if len(exact) == 1 else None

    async def refresh(self, session, kind, key):
        token, now = kind+':'+key, self.clock()
        hit = cached(self.store, token, now)
        if (complete_ship(hit) if kind in ('ship','ship_mmsi') else hit): return hit[1]
        try:
            entity = await self.lookup(session, {'ship':'P458','ship_mmsi':'P587','port':'P1937','mid':'P2979','country':'P297'}[kind], key)
            result = None
            if entity:
                source = dict(source='Wikidata', url='https://www.wikidata.org/wiki/'+entity['id'], license='https://creativecommons.org/publicdomain/zero/1.0/')
                if kind in ('mid', 'country'):
                    codes = current_values(entity, 'P297', now)
                    code = codes[0] if len(codes)==1 and isinstance(codes[0], str) and re.fullmatch(r'[A-Z]{2}',codes[0]) else None
                    country_label = label(entity)
                    allocation_area = None
                    # Some MIDs identify a radio-registration area, e.g. Madeira,
                    # rather than a country/territory with its own ISO code.
                    if kind=='mid' and not code:
                        parent = single_ref(entity, 'P17', now)
                        if parent:
                            countries = (await self.request(session, action='wbgetentities', ids=parent, props='labels|claims', languages='en')).get('entities', {})
                            country = countries.get(parent, {})
                            codes = current_values(country, 'P297', now)
                            if len(codes)==1 and isinstance(codes[0],str) and re.fullmatch(r'[A-Z]{2}',codes[0]) and label(country):
                                allocation_area, country_label, code = label(entity), label(country), codes[0]
                    if country_label:
                        result = dict(name=LOCAL_COUNTRIES.get(code, country_label), code=code, allocation_area=allocation_area, **source)
                        if code: save_cache(self.store, 'country:'+code, result, now, 30*86400)
                elif kind == 'port':
                    coords = claim_values(entity, 'P625')
                    valid = [c for c in coords if isinstance(c, dict) and c.get('globe') == 'http://www.wikidata.org/entity/Q2'
                             and all(isinstance(c.get(k), (int, float)) and not isinstance(c[k], bool) and math.isfinite(c[k]) for k in ('longitude', 'latitude'))
                             and -180 <= c['longitude'] <= 180 and -85 <= c['latitude'] <= 85]
                    airport_types = {'Q62447', 'Q1248784', 'Q644371', 'Q1181900'}
                    is_airport = any(isinstance(v, dict) and v.get('id') in airport_types for v in claim_values(entity, 'P31'))
                    if usable_destination_name(label(entity)) and not is_airport:
                        country = country_name(self.store, key[:2], now)
                        country_id = single_ref(entity, 'P17', now)
                        if country_id and not country:
                            countries = (await self.request(session, action='wbgetentities', ids=country_id, props='labels', languages='en')).get('entities', {})
                            country = label(countries.get(country_id, {}))
                        result = dict(code=key.replace(' ', ''), name=label(entity), country=country, **source)
                        if len(valid) == 1: result['position'] = [valid[0]['longitude'], valid[0]['latitude']]
                else:
                    refs = {}
                    for prop, title in [('P289', 'Class'), ('P176', 'Builder'), ('P137', 'Operator'),
                                        ('P1071', 'Creation site'), ('P8047', 'Registry')]:
                        ref = single_ref(entity, prop, now)
                        if ref: refs[title] = ref
                    event = notable_event(entity, now)
                    if event: refs['Notable event'] = event
                    previous_role = past_value(entity, 'P366', now)
                    if isinstance(previous_role,dict) and re.fullmatch(r'Q\d+',previous_role.get('id','')):
                        refs['Former role'] = previous_role['id']
                    entities = {}
                    if refs:
                        entities = (await self.request(session, action='wbgetentities', ids='|'.join(sorted(set(refs.values()))), props='labels|claims', languages='en')).get('entities', {})
                    facts = [dict(label=title, value=label(entities.get(qid, {}))) for title, qid in refs.items()
                             if title in ('Class','Builder','Operator','Notable event','Former role') and label(entities.get(qid, {}))]
                    capacity = current_values(entity, 'P1083', now)
                    if len(capacity)==1 and isinstance(capacity[0],dict) and capacity[0].get('unit')=='1':
                        try:
                            amount = float(capacity[0]['amount'])
                            if math.isfinite(amount) and amount.is_integer() and 1<=amount<=100000:
                                facts.append(dict(label='Capacity',value=f'{int(amount):,} people'))
                        except (ValueError,KeyError,TypeError): pass
                    former = past_value(entity, 'P1448', now) or past_value(entity, 'P2561', now)
                    if isinstance(former,dict) and former.get('language')=='en' and text(former.get('text')):
                        facts.append(dict(label='Former name',value=text(former['text'])))
                    dates = claim_values(entity, 'P729')
                    if len(dates) == 1 and isinstance(dates[0], dict) and dates[0].get('precision', 0) >= 9:
                        match = re.match(r'^\+(\d{4})-', dates[0].get('time', ''))
                        if match and 1700 <= int(match[1]) <= datetime.fromtimestamp(now, timezone.utc).year:
                            facts.append(dict(label='In service', value=match[1]))
                    registry = entities.get(refs.get('Registry'), {})
                    registry_country = dict(value=label(registry), source='Wikidata', url=source['url'], fetched_at=iso(now)) if label(registry) else None
                    site_id = refs.get('Creation site')
                    method = 'creation_site'
                    if not site_id:
                        builder_id = refs.get('Builder')
                        builder = entities.get(builder_id, {})
                        # A company headquarters is not a construction site. Only
                        # an explicitly identified shipyard is eligible as fallback.
                        types = claim_values(builder, 'P31')
                        if any(isinstance(v, dict) and v.get('id')=='Q190928' for v in types):
                            site_id, method = builder_id, 'builder_shipyard'
                    site = entities.get(site_id, {})
                    country_id = single_ref(site, 'P17', now) if site else None
                    built_in = None
                    if country_id:
                        countries = (await self.request(session, action='wbgetentities', ids=country_id, props='labels', languages='en')).get('entities', {})
                        if label(countries.get(country_id, {})):
                            built_in = dict(value=label(countries[country_id]), label='Built in' if method=='creation_site' else 'Shipyard country',
                                            method=method, site=label(site), source='Wikidata',
                                            url='https://www.wikidata.org/wiki/'+site_id, fetched_at=iso(now))
                    if facts or registry_country or built_in:
                        result = dict(facts=facts[:10], registry_country=registry_country, built_in=built_in, story_version=1, **source)
            save_cache(self.store, token, result, now, 30*86400 if result else 7*86400)
            return result
        except EnrichmentBudgetExhausted:
            # A budget limit says nothing about whether a record exists.
            return None
        except Exception as exc:
            log.warning('optional_enrichment_unavailable kind=%s error=%s', kind, type(exc).__name__)
            save_cache(self.store, token, hit[1] if hit else None, now, 3600)
            return None

    async def portnet(self, session):
        now = self.clock()
        if self.provider != 'digitraffic' or now-float(self.store.state('portnet_attempt') or 0) < 3600: return
        self.store.state('portnet_attempt', now)
        try:
            async with session.get('https://meri.digitraffic.fi/api/port-call/v1/port-calls', headers=HEADERS) as response:
                response.raise_for_status()
                data = await response.json()
            # Retain only identifiers, ports and actual event times. No agents, masters,
            # customs records, contact details or full raw response are persisted.
            for call in data['portCalls']:
                try:
                    ts = epoch(call['portCallTimestamp'])
                    if not 0 <= now-ts < 7*86400 or call.get('portToVisit') not in ('FIHEL', 'FITKU', 'FIRAU'): continue
                    areas = call.get('portAreaDetails', [])
                    arrivals = [epoch(a['ata']) for a in areas if a.get('ata')]
                    departures = [epoch(a['atd']) for a in areas if a.get('atd')]
                    clean = dict(port=call['portToVisit'], previous=port_key(call.get('prevPort')),
                                 imo=imo(call.get('imoLloyds')), mmsi=mmsi(call.get('mmsi')),
                                 nationality=call.get('nationality') if re.fullmatch(r'[A-Z]{2}', str(call.get('nationality',''))) else None,
                                 ata=min(arrivals) if arrivals else None, atd=max(departures) if departures else None)
                    self.store.save_call(str(call['portCallId']), ts, clean)
                except (ValueError, KeyError, TypeError): continue
            self.store.commit()
        except Exception as exc:
            log.warning('optional_portnet_unavailable error=%s', type(exc).__name__)

    async def run(self):
        import aiohttp
        async with aiohttp.ClientSession(trust_env=True, timeout=aiohttp.ClientTimeout(total=30, sock_connect=10)) as session:
            while True:
                await self.portnet(session)
                self.plan_prefetch()
                if await self.process_next(session): continue
                try: await asyncio.wait_for(self.wake.wait(), timeout=60)
                except asyncio.TimeoutError: pass
                self.wake.clear()
