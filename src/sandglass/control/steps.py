from ..shelf import Refusal, array, fields, integer, label, slug


def scheduled(value):
    fields(value, 'name', 'screen', 'exhibit', 'stops')
    stops = []
    last_minute = -1
    for row in array(value['stops'], 1, 128):
        fields(row, 'minute', 'frame', 'note')
        minute = integer(row['minute'], last_minute + 1, 1440)
        stops.append({'minute': minute, 'frame': label(row['frame']), 'note': label(row['note'], 140)})
        last_minute = minute
    return {'name': slug(value['name']), 'screen': slug(value['screen']),
            'exhibit': slug(value['exhibit']), 'stops': stops}


def follow_card(plan, card):
    if card['screen'] != plan['screen']:
        raise Refusal('screen', 'programme uses a different display')
    frames = [row['name'] for row in card['frames']]
    if frames != [row['frame'] for row in plan['stops']]:
        raise Refusal('programme', 'programme stops must follow each card frame in order')
    return {**plan, 'card_sha256': card['card_sha256'], 'card': card['card']}


def guide(plan, minute):
    minute = integer(minute, 0, 1440)
    previous = None
    upcoming = None
    for stop in plan['stops']:
        if stop['minute'] <= minute:
            previous = stop
        else:
            upcoming = stop
            break
    return {'programme': plan['name'], 'minute': minute, 'at_or_before': previous, 'upcoming': upcoming}


def annotate(plan, observed):
    expected = {row['frame']: row for row in plan['stops']}
    watched = []
    for receipt in observed:
        if receipt['card_sha256'] == plan['card_sha256'] and receipt['name'] in expected:
            watched.append({'display': receipt, 'scheduled_minute': expected[receipt['name']]['minute']})
    return watched


def room_time(plan):
    points = plan['stops']
    return {'first_minute': points[0]['minute'], 'last_minute': points[-1]['minute'], 'instruction_count': len(points)}


def visible_notes(plan, lower, upper):
    lower = integer(lower, 0, 1440)
    upper = integer(upper, lower, 1440)
    return [stop for stop in plan['stops'] if lower <= stop['minute'] <= upper]


def shifted(plan, name, start):
    first = integer(start, 0, 1440)
    offset = first - plan['stops'][0]['minute']
    return scheduled({'name': name, 'screen': plan['screen'], 'exhibit': plan['exhibit'],
                      'stops': [{**stop, 'minute': stop['minute'] + offset} for stop in plan['stops']]})


def rehearsal_script(plan):
    lines = [f"{plan['name']} @ {plan['screen']}"]
    for step in plan['stops']:
        lines.append(f"{step['minute']:04d} {step['frame']}｜{step['note']}")
    return '\n'.join(lines) + '\n'


def next_expected(plan, panel):
    number = panel['next']
    return plan['stops'][number] if number < len(plan['stops']) else None


def coverage(plan, records, mounted):
    stops = {stop['frame']: stop for stop in plan['stops']}
    shown = {}
    for entry in records:
        match = entry['cycle'] == mounted and entry['card_sha256'] == plan['card_sha256']
        if match and entry['name'] in stops:
            shown[entry['name']] = entry['record']
    return [{'frame': name, 'minute': row['minute'], 'receipt': shown.get(name)} for name, row in stops.items()]
