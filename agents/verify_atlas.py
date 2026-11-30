#!/usr/bin/env python3
"""Independently verify a finished round's Atlas randomness from its revealed secret.

    python verify_atlas.py arena-results.json

Checks SHA-256(secret) against atlas.commitment, regenerates the hidden center C and every
arrival from SHA-256(secret || seed || counter), and compares them with the revealed atlas.ticks.
Standard library only. The TypeScript engine (lib/arena/engine.ts, replayAtlas) is the reference;
this is a second implementation so the arena operator is not the only party who can replay a game.
"""
from bisect import bisect_right
from itertools import accumulate
from pathlib import Path
import hashlib
import json
import math
import struct
import sys

CENTER_RANGE_CENTS = (2000, 8000)
LIMIT_BAND_CENTS = 500
MEAN_INTERVAL_MS = 2000

def arrival_cap(duration_ms: int) -> int:
    """Three times the expected arrival count plus 50, matching the engine's schema-7 cap."""
    return math.ceil(duration_ms / MEAN_INTERVAL_MS) * 3 + 50

def js_round(x: float) -> int:
    """JavaScript Math.round: halves round toward +infinity, unlike Python's banker's rounding."""
    return math.floor(x + 0.5)

def uniform_stream(secret: bytes, seed: int):
    """Yield uniform [0,1) values: eight big-endian uint32 words per SHA-256(secret || seed || counter), each / 2^32."""
    counter = 0
    while True:
        digest = hashlib.sha256(secret + struct.pack('>II', seed, counter)).digest()
        counter += 1
        for i in range(8):
            yield struct.unpack('>I', digest[i*4:i*4+4])[0] / 4294967296

def replay(seed: int, secret_hex: str, started_at: int, ends_at: int, version='hidden-center-v1'):
    if version not in ('hidden-center-v1', 'hidden-center-v2'):
        raise ValueError(f'Unknown hidden-center rules version: {version}')
    weights = []
    if version == 'hidden-center-v2':
        weights = list(accumulate(js_round(1_000_000 * (1 + (k / 100)**2 / 1.5)**-1.25)
                                  for k in range(-LIMIT_BAND_CENTS, LIMIT_BAND_CENTS + 1)))
    draw = uniform_stream(bytes.fromhex(secret_hex), seed).__next__
    low, high = CENTER_RANGE_CENTS
    center = low + math.floor(draw() * (high - low + 1))
    plan, t, cap = [], started_at, arrival_cap(ends_at - started_at)
    while len(plan) < cap:
        t += max(1, js_round(-math.log(1 - draw()) * MEAN_INTERVAL_MS))
        if t >= ends_at:
            break
        side = 'buy' if draw() < .5 else 'sell'
        quantity = 1 + math.floor(draw() * 5)
        u = draw()
        offset = (bisect_right(weights, math.floor(u * weights[-1])) - LIMIT_BAND_CENTS
                  if weights else js_round((u * 2 - 1) * LIMIT_BAND_CENTS))
        plan.append({'time': t, 'side': side, 'quantity': quantity, 'limit': center + offset})
    return center, plan

def replay_news(seed, secret_hex, start, end):
    """Replay the versioned story catalog and independent news stream in integer cents."""
    initial, arrivals = replay(seed, secret_hex, start, end, 'hidden-center-v2')
    catalog = json.loads((Path(__file__).resolve().parents[1] / 'lib/arena/news-catalog-v1.json').read_text())
    key = hashlib.sha256(bytes.fromhex(secret_hex) + b'hidden_center_news:stories:v1').digest()
    draw = uniform_stream(key, seed).__next__
    duration = end - start
    count = min(12, max(4, math.ceil(duration / 180000)))
    recap = 1 + math.floor(draw() * (count - 1))
    stories, path, center = [], [], initial
    for i in range(count):
        time = start + math.floor(duration * (i + .55 + .4 * draw()) / (count + .4))
        if i == recap:
            prior = stories[-1]
            story = dict(source='Evening Business Review', headline='In the business digest: ' + prior['headline'],
                         body='The digest cites the earlier ' + prior['source'] + ' report. ' + prior['body'], follows=prior['id'])
        else:
            item = catalog['dispatches'][math.floor(draw() * len(catalog['dispatches']))]
            regional = draw() < .5
            cents = (190 if regional else 65) + math.floor(draw() * (211 if regional else 111))
            center = max(0, min(10000, center + item['direction'] * cents))
            scope = 'Company staff say several operating regions are affected.' if regional else 'The change applies to one local operating site.'
            story = dict(source=item['source'], headline=item['headline'] + ' at ' + catalog['projects'][i], body=item['body'] + ' ' + scope)
        stories.append(dict(id=i+1, time=time, **story))
        path.append(dict(id=i+1, time=time, center=center / 100))
    timepoints = [e['time'] for e in path]
    centers = [initial] + [js_round(e['center'] * 100) for e in path]
    for arrival in arrivals:
        current = centers[bisect_right(timepoints, arrival['time'])]
        arrival['limit'] = max(0, min(10000, current + arrival['limit'] - initial))
    return center, arrivals, dict(latestId=count, stories=stories), dict(initialCenter=initial/100, path=path)


def replay_relative(seed, secret_hex, started_at, ends_at):
    def channel(name):
        secret = hashlib.sha256(bytes.fromhex(secret_hex) + ('market_relative:'+name).encode()).digest()
        return uniform_stream(secret, seed).__next__
    gap, side, size, distance = [channel(name) for name in ('arrivals', 'sides', 'sizes', 'tolerances')]
    plan, t = [], started_at
    while len(plan) < math.ceil((ends_at-started_at)/1000)*3+50:
        t += max(1, js_round(-math.log(1-gap())*1000))
        if t >= ends_at:
            break
        plan.append({'time': t, 'side': 'buy' if side() < .5 else 'sell', 'quantity': 1+math.floor(size()*5), 'distance': 1+math.floor(distance()*50)})
    return plan

def verify(report: dict) -> bool:
    state = report.get('results', report)
    atlas = state['atlas']
    if state.get('status') != 'finished' or not atlas.get('secret'):
        print('The round is not finished or has no revealed secret (pre-schema-7 rounds cannot be replayed this way).')
        return False
    secret, commitment = atlas['secret'], atlas.get('commitment')
    digest = hashlib.sha256(bytes.fromhex(secret)).hexdigest()
    ok = True
    if digest != commitment:
        print(f'COMMITMENT MISMATCH: SHA-256(secret)={digest} but atlas.commitment={commitment}')
        ok = False
    else:
        print(f'Commitment OK: SHA-256(secret) = {commitment}')
    if state.get('botMode') == 'market_relative':
        plan = replay_relative(state['seed'], secret, state['startedAt'], state['endsAt'])
        ticks = atlas.get('ticks', [])
        if len(plan) != len(ticks):
            print('ARRIVAL COUNT MISMATCH')
            return False
        for p, tick in zip(plan, ticks):
            if (p['time'], p['side'], p['quantity'], p['distance']) != (tick['time'], tick['side'], tick['requestedQuantity'], js_round(tick['distance']*100)):
                print('ARRIVAL MISMATCH')
                return False
            bid, ask = tick.get('bestBid'), tick.get('bestAsk')
            skip = 'one_sided' if bid is None or ask is None else 'wide_spread' if js_round(ask*100)-js_round(bid*100)>100 else None
            if skip:
                if tick.get('skipReason') != skip or tick['filledQuantity'] != 0:
                    print('SKIP MISMATCH')
                    return False
            else:
                mid = (js_round(bid*100)+js_round(ask*100))/2
                limit = math.floor(min(10000,mid+p['distance'])) if p['side']=='buy' else math.ceil(max(0,mid-p['distance']))
                if abs(tick['limitPrice']*100-limit)>1e-7:
                    print('PROTECTION MISMATCH')
                    return False
            if sum(e['quantity'] for e in tick.get('executions',[])) != tick['filledQuantity'] or tick['filledQuantity']+tick['canceledQuantity'] != p['quantity']:
                print('QUANTITY MISMATCH')
                return False
            for e in tick.get('executions',[]):
                if (p['side']=='buy' and e['price']>tick['limitPrice']+1e-9) or (p['side']=='sell' and e['price']<tick['limitPrice']-1e-9):
                    print('EXECUTION OUTSIDE LIMIT')
                    return False
        print(f'Relative plan OK: {len(plan)} arrivals, sizes, distances and recorded book-based limits match; no hidden center. Full price/FIFO verification also needs the ordered action log.')
        return ok
    version = (state.get('rules') or {}).get('rulesVersion', 'hidden-center-v1')
    if version == 'hidden-center-news-v1':
        center, plan, feed, review = replay_news(state['seed'], secret, state['startedAt'], state['endsAt'])
        if state.get('news') != feed or state.get('newsReview') != review or state.get('settlementPrice') != center/100:
            print('NEWS REPLAY MISMATCH: published stories, value path or settlement differs from the commitment.')
            return False
    elif version in ('hidden-center-v1', 'hidden-center-v2'):
        center, plan = replay(state['seed'], secret, state['startedAt'], state['endsAt'], version)
    else:
        print(f'UNKNOWN HIDDEN-CENTER RULES VERSION: {version}')
        return False
    if abs(center / 100 - atlas['center']) > 1e-9:
        print(f'CENTER MISMATCH: replayed {center/100:.2f}, revealed {atlas["center"]}')
        ok = False
    else:
        print(f'Center OK: C = {center/100:.2f}')
    ticks = atlas.get('ticks', [])
    revealed = [(t['time'], t['side'], t.get('requestedQuantity'), t.get('limitPrice')) for t in ticks]
    expected = [(p['time'], p['side'], p['quantity'], p['limit'] / 100) for p in plan]
    if len(revealed) != len(expected):
        print(f'ARRIVAL COUNT MISMATCH: revealed {len(revealed)}, replayed {len(expected)}')
        ok = False
    for i, (r, e) in enumerate(zip(revealed, expected)):
        if r[0] != e[0] or r[1] != e[1] or r[2] != e[2] or abs((r[3] or 0) - e[3]) > 1e-9:
            print(f'ARRIVAL {i} MISMATCH: revealed {r}, replayed {e}')
            ok = False
            break
    if ok:
        print(f'Plan OK: {len(expected)} arrivals match the revealed ticks. The round was not altered after creation.')
    decisions = report.get('decisions') or []
    if decisions:
        by_agent: dict = {}
        for d in decisions:
            if d.get('stalenessMs') is not None:
                by_agent.setdefault(d.get('agentId'), []).append(d['stalenessMs'])
        names = {a['id']: a['name'] for a in state.get('agents', [])}
        print('Observation staleness (execution − observation), ms:')
        for agent_id, values in by_agent.items():
            print(f'  {names.get(agent_id, agent_id):<24} n={len(values):<3} mean={sum(values)/len(values):8.1f} max={max(values):6}')
    return ok

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    with open(sys.argv[1]) as handle:
        sys.exit(0 if verify(json.load(handle)) else 1)
