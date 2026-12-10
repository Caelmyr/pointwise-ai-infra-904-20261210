from ..language import decode
from ..shelf import Refusal, integer, label
from .surface import Table


def flatten(commands):
    table = Table()
    transcript = []
    for instruction in commands:
        active = table.active
        outcome = table.apply(instruction)
        event = instruction.receipt()
        if instruction.op == 'O':
            event['layer'] = table.active
        elif instruction.op == 'R':
            event['layer'] = instruction.parameters['layer']
            event['erased'] = outcome
        else:
            event['layer'] = active
        transcript.append(event)
    return {'table': table.summary(), 'commands': transcript}


def scan(chunks):
    return flatten(decode(chunks))


def locate(report, name):
    label(name)
    for frame in report['table']['frames']:
        if frame['name'] == name:
            return frame
    raise Refusal('missing', f'{name} was not photographed on this tape')


def inspect_cell(report, name, index):
    frame = locate(report, name)
    integer(index, 0, len(frame['cells']) - 1)
    return {'name': name, 'grid': index, 'color': frame['cells'][index],
            'visible': frame['visible'][index], 'frame_source': frame['source']}


def compare(report, name_before, name_after):
    before = locate(report, name_before)
    after = locate(report, name_after)
    changes = []
    for index, (left, right) in enumerate(zip(before['cells'], after['cells'])):
        if left == right and before['visible'][index] == after['visible'][index]:
            continue
        changes.append({'index': index, 'before': left, 'after': right,
                        'former_layer': before['visible'][index], 'new_layer': after['visible'][index]})
    return {'before': name_before, 'after': name_after, 'changes': changes}


def inventory(report):
    entries = []
    for item in report['commands']:
        if item['op'] == 'O':
            entries.append({'layer': item['layer'], 'opened': item['source'], 'deposits': []})
        elif item['op'] == 'D':
            entries[-1]['deposits'].append({'at': item['source'], 'first': item['data']['first'],
                                            'size': len(item['data']['colors'])})
        elif item['op'] == 'C':
            entries[-1]['closed'] = item['source']
        elif item['op'] == 'R':
            entry = next(row for row in entries if row['layer'] == item['layer'])
            entry.setdefault('erasures', []).append({'at': item['source'], 'grids': item['data']['grids'],
                                                     'erased': item['erased']})
    return entries


def strip_rows(report, first, limit):
    first = integer(first, 1, 128)
    limit = integer(limit, 1, 128)
    frames = report['table']['frames']
    rows = frames[first - 1:first - 1 + limit]
    cursor = first + limit if first - 1 + limit < len(frames) else None
    return {'frames': rows, 'next': cursor, 'total': len(frames)}


def colors_in_frame(report, name):
    frame = locate(report, name)
    counts = {}
    for cell in frame['cells']:
        counts[cell] = counts.get(cell, 0) + 1
    return {'name': name, 'counts': [{'color': c, 'cells': counts[c]} for c in sorted(counts)]}


def timeline(report, grid):
    index = integer(grid, 0, 5)
    return [{'name': row['name'], 'number': row['number'], 'color': row['cells'][index],
             'visible': row['visible'][index]} for row in report['table']['frames']]


def compare_span(report, first, last):
    before = locate(report, first)['number']
    after = locate(report, last)['number']
    if before > after:
        raise Refusal('range', 'the first frame should precede the last')
    chosen = report['table']['frames'][before - 1:after]
    results = []
    for left, right in zip(chosen, chosen[1:]):
        differences = [index for index, pair in enumerate(zip(left['cells'], right['cells'])) if pair[0] != pair[1]]
        results.append({'from': left['name'], 'to': right['name'], 'grids': differences})
    return results


def frame_chunks(report, name, size):
    view = locate(report, name)
    step = integer(size, 1, len(view['cells']))
    return [{'start': pos, 'colors': view['cells'][pos:pos + step], 'source': view['source']}
            for pos in range(0, len(view['cells']), step)]
