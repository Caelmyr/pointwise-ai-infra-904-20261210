from ..canvas import colors_in_frame, compare, compare_span, frame_chunks, inspect_cell, inventory, scan, strip_rows, timeline
from ..language import WireError
from ..shelf import Refusal, digest, integer, slug
from .intake import combine, fingerprint, recover_parts, slice_tape


AREA = 'captures'


class TapeCloset:
    def __init__(self, shelf):
        self.shelf = shelf

    def import_tape(self, payload):
        name, chunks = combine(payload)
        meta = fingerprint(chunks)
        try:
            proof = scan(chunks)
        except WireError as exc:
            return self.quarantine(name, meta, chunks, exc)
        stored = {'name': name, 'state': 'verified', **meta, **proof, 'tape': b''.join(chunks).hex()}
        self.shelf.immutable(AREA, name, stored)
        return self.preview(name)

    def quarantine(self, name, meta, chunks, failure):
        stored = {'name': name, 'state': 'denied', **meta, 'tape': b''.join(chunks).hex(),
                  'error': {'offset': failure.offset, 'reason': failure.reason}}
        self.shelf.immutable(AREA, name, stored)
        return self.preview(name)

    def read(self, name):
        return self.shelf.read(AREA, slug(name))

    def preview(self, name):
        found = self.read(name)
        return {key: val for key, val in found.items() if key != 'tape'}

    def verified(self, name):
        result = self.preview(name)
        if result['state'] != 'verified':
            raise Refusal('denied', 'a quarantined tape has no usable photographic record')
        return result

    def raw(self, name, first, stop):
        found = self.read(name)
        tape = bytes.fromhex(found['tape'])
        if digest(tape) != found['tape_sha256']:
            raise Refusal('integrity', 'stored tape bytes fail their fingerprint')
        return {'name': found['name'], **slice_tape(tape, first, stop)}

    def marks(self, name):
        found = self.verified(name)
        return {'name': name, 'layers': inventory(found)}

    def trace(self, name, frame, grid):
        return {'tape': name, **inspect_cell(self.verified(name), frame, grid)}

    def delta(self, name, frame_from, frame_to):
        return {'tape': name, **compare(self.verified(name), frame_from, frame_to)}

    def palette(self, name, frame):
        return {'tape': name, **colors_in_frame(self.verified(name), frame)}

    def storyboard(self, name, first, limit):
        return strip_rows(self.verified(name), first, limit)

    def catalog(self):
        cards = []
        for name in self.shelf.names(AREA):
            row = self.read(name)
            cards.append({field: row[field] for field in ('name', 'state', 'length', 'tape_sha256')})
        return cards

    def evidence(self, name):
        found = self.verified(name)
        return {'origin': found['tape_sha256'], 'frames': [frame['name'] for frame in found['table']['frames']],
                'source_kind': 'tape', 'ref': name}

    def command_slice(self, name, step):
        report = self.verified(name)
        step = integer(step, 1, len(report['commands']))
        command = report['commands'][step - 1]
        return {'command': command, 'wire': self.raw(name, *command['source'])}

    def repackage(self, name, splits):
        stored = self.read(name)
        raw = bytes.fromhex(stored['tape'])
        if digest(raw) != stored['tape_sha256']:
            raise Refusal('integrity', 'stored tape bytes fail their fingerprint')
        pieces = recover_parts(raw, splits)
        return {'tape': name, 'size': len(raw), 'pieces': pieces, 'sha256': stored['tape_sha256']}

    def source_for_frame(self, name, frame):
        base = self.verified(name)
        for moment in base['table']['frames']:
            if moment['name'] == frame:
                spans = {tuple(row['source']) for row in moment['visible'] if row}
                spans.add(tuple(moment['source']))
                return {'frame': frame, 'evidence': [self.raw(name, *span) for span in sorted(spans)]}
        raise Refusal('missing', 'frame has no evidence from this tape')

    def grid_history(self, tape, grid):
        return timeline(self.verified(tape), grid)

    def motion_log(self, tape, first, last):
        return compare_span(self.verified(tape), first, last)

    def scanner_strip(self, tape, name, size):
        return {'tape': tape, 'image': name, 'parts': frame_chunks(self.verified(tape), name, size)}
