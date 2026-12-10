from collections import Counter

from ..language import GRIDS
from ..shelf import Refusal, array, digest, fields, integer, label, raw_json, slug


def bitmap(values, count):
    return [integer(color, 0, 9) for color in array(values, count, count)]


def image(row, width):
    fields(row, 'name', 'colors')
    cleaned = {'name': label(row['name']), 'colors': bitmap(row['colors'], width)}
    return {**cleaned, 'pixel_sha256': digest(raw_json(cleaned['colors']))}


def sheet(value):
    fields(value, 'name', 'label', 'width', 'frames')
    width = integer(value['width'], 1, GRIDS)
    frames = [image(raw, width) for raw in array(value['frames'], 1, 128)]
    if len({frame['name'] for frame in frames}) != len(frames):
        raise Refusal('frame', 'an edit sheet needs distinct frame names')
    return {'name': slug(value['name']), 'label': label(value['label']), 'width': width, 'frames': frames}


def contact_sheet(layout):
    return [{'number': index, 'name': row['name'], 'colors': row['colors'],
             'pixel_sha256': row['pixel_sha256']}
            for index, row in enumerate(layout['frames'], 1)]


def grid_changes(layout, first, second):
    left, right = (find(layout, spot) for spot in (first, second))
    return {'frames': [first, second], 'deltas': [
        {'grid': index, 'before': a, 'after': b}
        for index, (a, b) in enumerate(zip(left['colors'], right['colors'])) if a != b]}


def find(layout, frame_name):
    label(frame_name)
    for frame in layout['frames']:
        if frame['name'] == frame_name:
            return frame
    raise Refusal('missing', 'frame is absent from this edit sheet')


def occupancy(layout):
    counts = Counter(color for frame in layout['frames'] for color in frame['colors'])
    return {'width': layout['width'], 'frames': len(layout['frames']),
            'slots': sum(counts.values()), 'painted': sum(counts.values()) - counts[0],
            'colors': [{'color': k, 'count': counts[k]} for k in sorted(counts)]}


def rename(layout, title_by_name):
    if not isinstance(title_by_name, dict) or not title_by_name:
        raise Refusal('rename', 'provide the names to change')
    for prior, new in title_by_name.items():
        find(layout, prior)
        label(new)
    return {'label': layout['label'], 'width': layout['width'], 'frames': [
        {'name': title_by_name.get(row['name'], row['name']), 'colors': row['colors']} for row in layout['frames']]}


def join_sheets(name, title, groups):
    width = groups[0]['width']
    frames = []
    for group in groups:
        if group['width'] != width:
            raise Refusal('width', 'combined edit sheets must share the same grid')
        for item in group['frames']:
            frames.append({'name': item['name'], 'colors': item['colors']})
    return sheet({'name': name, 'label': title, 'width': width, 'frames': frames})


def color_proofs(layout, lens):
    lens = integer(lens, 0, 9)
    return [{'number': number, 'frame': image['name'],
             'slots': [index for index, color in enumerate(image['colors']) if color == lens]}
            for number, image in enumerate(layout['frames'], 1)]


def grid_crop(layout, name, first, width):
    first = integer(first, 0, layout['width'] - 1)
    width = integer(width, 1, layout['width'] - first)
    limit = first + width
    return sheet({'name': name, 'label': layout['label'], 'width': width,
                  'frames': [{'name': row['name'], 'colors': row['colors'][first:limit]} for row in layout['frames']]})


def condense_sheet(layout, name):
    width = layout['width']
    if width % 2:
        raise Refusal('width', 'condensing pairs requires an even grid width')
    frames = [{'name': row['name'],
               'colors': [max(pair) for pair in zip(row['colors'][::2], row['colors'][1::2])]}
              for row in layout['frames']]
    return sheet({'name': name, 'label': layout['label'], 'width': width // 2, 'frames': frames})


def trace_replacement(layout, new_name, replacement_name, pixels):
    find(layout, replacement_name)
    edited = [{'name': row['name'], 'colors': pixels if row['name'] == replacement_name else row['colors']}
              for row in layout['frames']]
    return sheet({'name': new_name, 'label': layout['label'], 'width': layout['width'], 'frames': edited})
