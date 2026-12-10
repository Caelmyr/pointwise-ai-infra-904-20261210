from ..shelf import Refusal, digest, integer, raw_json


def first_light(device):
    return {'device': device, 'mounted': None, 'next': 0, 'displayed': None, 'history': [], 'cycle': 0,
            'actions': {}}


def attach(state, card):
    version = {'exhibit': card['exhibit'], 'card': card['card'], 'sha256': card['card_sha256'], 'width': card['width']}
    if state['mounted'] == version:
        return state
    if state['mounted'] is not None:
        raise Refusal('mounted', 'unmount the current card before loading another')
    return {**state, 'mounted': version, 'next': 0, 'displayed': None, 'cycle': state['cycle'] + 1}


def expose(state, card):
    at = state['next']
    if at == len(card['frames']):
        return state, {'state': 'end-of-card', 'device': state['device'], 'card': card['card'], 'shown': None,
                       'last': state['displayed']}
    frame = card['frames'][at]
    if frame['number'] != at + 1 or digest(raw_json(frame['colors'])) != frame['pixel_sha256']:
        raise Refusal('integrity', 'frame sequence or pixel contents are damaged')
    receipt = {'record': len(state['history']) + 1, 'device': state['device'], 'cycle': state['cycle'],
               'exhibit': card['exhibit'], 'card': card['card'], 'card_sha256': card['card_sha256'],
               'number': frame['number'], 'name': frame['name'], 'pixels': frame['colors'],
               'pixel_sha256': frame['pixel_sha256'], 'width': card['width']}
    next_state = {**state, 'next': at + 1, 'displayed': receipt, 'history': [*state['history'], receipt]}
    return next_state, {'state': 'shown', 'device': state['device'], 'shown': receipt}


def detach(state, expected):
    if state['mounted'] is None:
        return state
    if state['mounted']['exhibit'] != expected:
        raise Refusal('mounted', 'a different exhibit is loaded')
    return {**state, 'mounted': None, 'next': 0, 'displayed': None}


def sequence(state, after, limit):
    after = integer(after, 0, 2**31 - 1)
    limit = integer(limit, 1, 128)
    entries = state['history'][after:after + limit]
    return {'device': state['device'], 'after': after, 'entries': entries,
            'next': after + limit if after + limit < len(state['history']) else None}


def lamp_panel(state):
    return {key: state[key] for key in ('device', 'mounted', 'next', 'displayed', 'cycle')}


def photometer(records, low, high):
    counts = [0] * 10
    for snapshot in records:
        for cell in snapshot['pixels'][low:high]:
            counts[cell] += 1
    return {'frames': len(records), 'cells': sum(counts),
            'bands': [{'color': color, 'samples': amount} for color, amount in enumerate(counts) if amount]}


def playback_text(records):
    lines = []
    for snapshot in records:
        palette = ''.join(str(color) for color in snapshot['pixels'])
        lines.append(f"{snapshot['record']:04d}/{snapshot['cycle']} {snapshot['number']} {palette} {snapshot['name']}")
    return '\n'.join(lines) + ('\n' if lines else '')


def visible_delta(old, new):
    if old['card_sha256'] != new['card_sha256'] or old['cycle'] != new['cycle']:
        raise Refusal('exhibit', 'compare records from one mounting of the same card')
    return [{'grid': index, 'former': a, 'later': b}
            for index, (a, b) in enumerate(zip(old['pixels'], new['pixels'])) if a != b]
