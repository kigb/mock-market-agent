"""Read-only audit of logged arena tool calls. Emits aggregate JSON, never credentials."""
import argparse
import collections
import bisect
import gzip
import json
from pathlib import Path
import re
import sqlite3


def audit_archive(directory):
    """Audit exported traces and independently reconcile the complete fill stream."""
    with gzip.open(directory / 'round-trace.json.gz', 'rt') as stream:
        trace = json.load(stream)
    state = trace['results']
    start = state['startedAt']
    agents = {a['id']: a for a in state['agents']}
    balances = {key: [0, 0] for key in agents}
    programs, seats, reversals = {}, [], []
    for trajectory in trace['trajectories']:
        aid = trajectory['agentId']
        if not agents[aid].get('strategyTools'):
            continue
        calls, results, specs = collections.Counter(), collections.Counter(), []
        for row in trajectory['messages']:
            message = row['message']
            for call in message.get('tool_calls', []):
                function = call['function']
                calls[function['name']] += 1
            if message.get('role') == 'tool':
                result = json.loads(message['content'])
                if result.get('action') == 'set_strategy':
                    results['installed' if result.get('ok') else 'failed'] += 1
        # Only successfully applied programs govern fills. Join tool results to their calls.
        pending = {}
        for row in trajectory['messages']:
            message = row['message']
            for call in message.get('tool_calls', []):
                if call['function']['name'] == 'set_strategy':
                    pending[call['id']] = json.loads(call['function']['arguments'])
            if message.get('role') == 'tool' and message.get('tool_call_id') in pending:
                result = json.loads(message['content'])
                if result.get('ok'):
                    specs.append((row['time'], result['result']['version'], pending[message['tool_call_id']]))
        specs.sort(key=lambda entry: entry[0])
        programs[aid] = ([item[0] for item in specs], specs)
        decisions = [d for d in trace['decisions'] if d['agentId'] == aid and d['source'] == 'server']
        seats.append({'name': agents[aid]['name'], 'calls': dict(calls), 'strategyResults': dict(results),
                      'serverRecords': len(decisions),
                      'noActionRecords': sum(not d['actions'] for d in decisions),
                      'automaticRejections': agents[aid].get('program', {}).get('rejected', 0)})
    with (directory / 'fills.ndjson').open() as stream:
        fills = sorted(map(json.loads, stream), key=lambda f: (f['time'], f['id']))
    for fill in fills:
        sign = 1 if fill['side'] == 'buy' else -1
        for aid, direction in ((fill['taker'], sign), (fill['maker'], -sign)):
            if aid not in balances:
                continue
            before = balances[aid][0]
            balances[aid][0] += direction * fill['quantity']
            balances[aid][1] -= direction * fill['quantity'] * fill['priceCents']
            after = balances[aid][0]
            if before * after >= 0 or aid not in programs:
                continue
            times, specs = programs[aid]
            index = bisect.bisect_right(times, fill['time']) - 1
            if index < 0:
                continue
            _, version, spec = specs[index]
            side = 'buy' if direction > 0 else 'sell'
            pattern = r'position\s*<\s*0' if side == 'buy' else r'position\s*>\s*0'
            guards = [o for o in spec.get('orders', []) if o['side'] == side
                      and '||' not in o.get('when', '')
                      and any(re.fullmatch(pattern, term.strip()) for term in o.get('when', '').split('&&'))]
            if guards:
                reversals.append({'agent': agents[aid]['name'], 'seconds': round((fill['time']-start)/1000, 3),
                                  'version': version, 'before': before, 'after': after,
                                  'quantity': fill['quantity'], 'price': fill['priceCents']/100,
                                  'fillId': fill['id']})
    return {'gameId': state['id'], 'durationSeconds': state['durationMs']/1000, 'fillCount': len(fills),
            'seats': seats, 'reversalsWhileClosingGuardInstalled': reversals,
            'reconciliation': [{'agent': agents[aid]['name'], 'positionMatches': pos == agents[aid]['position'],
                                'cashDifference': round(cash/100-agents[aid]['cash'], 8)}
                               for aid, (pos, cash) in balances.items()],
            'limitations': ['Exported messages are normalized; original provider HTTP responses are unavailable.',
                            'Fills do not carry order IDs; a closing guard installed at fill time is not proof of order provenance.',
                            'Observational audit, not a counterfactual P&L estimate.']}


def audit(database, log_dir):
    connection = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    games, errors = [], collections.Counter()
    for log in sorted(log_dir.glob('*.md')):
        match = re.search(r'game_[\w-]+', log.stem)
        if not match:
            continue
        game_id = match[0]
        row = connection.execute('SELECT state FROM arena_games WHERE id=?', (game_id,)).fetchone()
        if row is None:
            games.append({'gameId': game_id, 'missingFromDatabase': True})
            continue
        state = json.loads(row[0])
        seats = []
        for agent in state['agents']:
            if not agent.get('strategyTools'):
                continue
            calls, results, guards = collections.Counter(), collections.Counter(), []
            for message, at in connection.execute(
                'SELECT message,created_at FROM arena_messages WHERE game_id=? AND agent_id=? ORDER BY id',
                (game_id, agent['id']),
            ):
                message = json.loads(message)
                for call in message.get('tool_calls', []):
                    fn = call['function']
                    calls[fn['name']] += 1
                    if fn['name'] != 'set_strategy':
                        continue
                    try:
                        args = json.loads(fn['arguments'])
                    except (ValueError, TypeError):
                        continue
                    for i, order in enumerate(args.get('orders', [])):
                        when = order.get('when', '').strip()
                        if (order.get('side') == 'buy' and re.fullmatch(r'position\s*(?:>|>=)\s*-\d+(?:\.\d+)?', when)
                                or order.get('side') == 'sell' and re.fullmatch(r'position\s*(?:<|<=)\s*\d+(?:\.\d+)?', when)):
                            guards.append({'seconds': round((at-state['startedAt'])/1000, 3),
                                           'slot': i, 'side': order['side'], 'when': when})
                if message.get('role') == 'tool':
                    result = json.loads(message['content'])
                    if result.get('action') == 'set_strategy':
                        results['installed' if result.get('ok') else 'failed'] += 1
            seats.append({'name': agent['name'], 'calls': dict(calls), 'strategyResults': dict(results),
                          'automaticActions': agent.get('autoActions', 0),
                          'automaticRejections': agent.get('autoRejects', 0), 'inventoryGuardWarnings': guards})
        for actions, in connection.execute('SELECT actions FROM arena_decisions WHERE game_id=?', (game_id,)):
            for action in json.loads(actions or '[]'):
                if action.get('ok') is False or action.get('action') == 'provider_error':
                    # Do not emit raw arguments or arbitrary provider text.
                    error = action.get('error', '')
                    category = ('invalid_tool_arguments' if action.get('action') == 'invalid_tool_arguments'
                                else 'post_only_cross' if 'POST_ONLY' in error
                                else 'order_unavailable' if 'Order not found' in error
                                else 'deadline' if 'Game ended' in error or 'deadline' in error
                                else 'empty_model_reply' if 'no trading decision' in error
                                else 'provider_timeout' if 'timed out' in error
                                else 'other')
                    errors[category] += 1
        games.append({'gameId': game_id, 'log': str(log), 'durationSeconds': state['durationMs']/1000, 'seats': seats})
    target = 'game_50811974-aaac-4ce1-bb1a-0b7514ca24d0'
    target_present = connection.execute('SELECT 1 FROM arena_games WHERE id=?', (target,)).fetchone() is not None
    connection.close()
    return {'games': games, 'errorCategories': dict(errors), 'thirtyMinuteGamePresent': target_present,
            'limitations': ['Observational audit, not a counterfactual P&L estimate.',
                            'Only rounds represented by Markdown logs in the selected directory are counted.',
                            'Inventory guard warnings are advisory; intent cannot be inferred from a formula alone.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--database', type=Path)
    source.add_argument('--archive-dir', type=Path)
    parser.add_argument('--log-dir', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.database and not args.log_dir:
        parser.error('--log-dir is required with --database')
    report = audit_archive(args.archive_dir) if args.archive_dir else audit(args.database, args.log_dir)
    result = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result)
    else:
        print(result, end='')
