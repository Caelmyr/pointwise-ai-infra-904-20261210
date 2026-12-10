from ..language import GRIDS
from ..shelf import Refusal, array, digest, fields, integer, raw_json, slug


def screen(value):
    fields(value, 'name', 'slots', 'supported_widths')
    widths = [integer(width, 1, GRIDS) for width in array(value['supported_widths'], 1, GRIDS)]
    if len(set(widths)) != len(widths):
        raise Refusal('width', 'display widths may be filed once each')
    return {'name': slug(value['name']), 'slots': integer(value['slots'], 1, 768), 'supported_widths': sorted(widths)}


def commission(value):
    fields(value, 'exhibit', 'screen', 'edit', 'card')
    return {field: slug(value[field]) for field in ('exhibit', 'screen', 'edit', 'card')}


def compile_card(order, template, display):
    width = template['width']
    slots = width * len(template['frames'])
    if width not in display['supported_widths']:
        raise Refusal('width', 'edit grid does not fit the screen')
    if slots > display['slots']:
        raise Refusal('slots', 'the exhibit card exceeds display memory')
    frames = []
    for index, image in enumerate(template['frames'], 1):
        frames.append({'name': image['name'], 'number': index, 'colors': image['colors'],
                       'pixel_sha256': image['pixel_sha256']})
    sealed = {**order, 'width': width, 'used': slots, 'remaining': display['slots'] - slots,
              'frames': frames, 'edit_sha256': template['edit_sha256'], 'made_from': template['made_from']}
    return {**sealed, 'card_sha256': digest(raw_json(sealed))}


def validate_card(data, chosen):
    published = data.get('card_sha256')
    if published != digest(raw_json({key: val for key, val in data.items() if key != 'card_sha256'})):
        raise Refusal('integrity', 'card payload does not match its seal')
    if data['screen'] != chosen['name'] or data['width'] not in chosen['supported_widths']:
        raise Refusal('screen', 'card is bound to a different display')
    if data['used'] > chosen['slots']:
        raise Refusal('slots', 'this screen cannot load the whole card')
    return data


def posted(card):
    return {'card': card['card'], 'exhibit': card['exhibit'], 'screen': card['screen'],
            'sha256': card['card_sha256'], 'cells': card['used'], 'remaining': card['remaining'],
            'width': card['width'], 'frames': [{'name': f['name'], 'number': f['number']} for f in card['frames']]}


def support(raw, device, allowed):
    device_name = slug(device)
    if raw['name'] != device_name:
        raise Refusal('screen', 'equipment alias does not match the selected screen')
    if raw['slots'] < allowed['used']:
        raise Refusal('slots', 'equipment lacks sufficient cell memory')
    if allowed['width'] not in raw['supported_widths']:
        raise Refusal('width', 'equipment lacks the correct display grid')
    return {'screen': device_name, 'width': allowed['width'], 'capacity': raw['slots'],
            'used': allowed['used'], 'headroom': raw['slots'] - allowed['used']}


def inventory(card):
    by_digest = {}
    for image in card['frames']:
        row = by_digest.setdefault(image['pixel_sha256'], [])
        row.append({'name': image['name'], 'number': image['number']})
    return {'card': card['card'], 'width': card['width'], 'physical_cell_slots': card['used'],
            'distinct_bitmaps': len(by_digest),
            'bitmap_uses': [{'digest': key, 'frames': names} for key, names in by_digest.items()]}


def export_pxl(card):
    lines = [f"PXL1 {card['width']} {len(card['frames'])} {card['card_sha256']}"]
    for row in card['frames']:
        numbers = ''.join(str(value) for value in row['colors'])
        lines.append(f"{row['number']:03d} {numbers} {row['pixel_sha256']}")
    return '\n'.join(lines) + '\n'


def rendition(card, number):
    index = integer(number, 1, len(card['frames']))
    item = card['frames'][index - 1]
    return {'exhibit': card['exhibit'], 'card': card['card'], 'card_sha256': card['card_sha256'], 'width': card['width'], **item}
