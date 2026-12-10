from ..archive import TapeCloset
from ..shelf import Refusal, array, digest, raw_json, slug
from .layout import color_proofs, condense_sheet, contact_sheet, find, grid_changes, grid_crop, join_sheets, occupancy, rename, sheet, trace_replacement

AREA = 'edits'


class FrameDesk:
    def __init__(self, shelf):
        self.shelf = shelf

    def file(self, value):
        data = sheet(value)
        return self._save(data, {'kind': 'manual'})

    def _save(self, data, origin):
        body = {**data, 'made_from': origin}
        body['edit_sha256'] = digest(raw_json(body))
        return self.shelf.immutable(AREA, data['name'], body)

    def get(self, name):
        return self.shelf.read(AREA, slug(name))

    def from_tape(self, tape, name, selection):
        original = TapeCloset(self.shelf).verified(tape)
        selected = array(selection, 1, 128)
        remaining = set()
        by_name = {frame['name']: frame['cells'] for frame in original['table']['frames']}
        chosen = []
        for title in selected:
            if not isinstance(title, str) or title not in by_name or title in remaining:
                raise Refusal('frame', 'choose distinct frames from the photographed tape')
            remaining.add(title)
            chosen.append({'name': title, 'colors': by_name[title]})
        built = sheet({'name': name, 'label': tape, 'width': len(chosen[0]['colors']), 'frames': chosen})
        return self._save(built, {'kind': 'verified-tape', 'name': tape, 'sha256': original['tape_sha256']})

    def proof(self, name):
        data = self.get(name)
        return {'edit': name, 'width': data['width'], 'frames': contact_sheet(data),
                'edit_sha256': data['edit_sha256']}

    def changed_cells(self, name, before, after):
        return grid_changes(self.get(name), before, after)

    def inspect(self, name):
        layout = self.get(name)
        return {'name': name, 'label': layout['label'], 'origin': layout['made_from'], **occupancy(layout)}

    def fork(self, current, edited, title_by_name):
        original = self.get(current)
        renamed = sheet({'name': edited, **rename(original, title_by_name)})
        return self._save(renamed, {'kind': 'edit', 'name': current, 'sha256': original['edit_sha256']})

    def frame(self, name, frame_name):
        result = find(self.get(name), frame_name)
        return {'sheet': name, **result}

    def roster(self):
        return [self.inspect(name) for name in self.shelf.names(AREA)]

    def join(self, name, title, sheets):
        if len(set(slug(key) for key in array(sheets, 1, 16))) != len(sheets):
            raise Refusal('edit', 'each edit sheet can be spliced once')
        layouts = [self.get(key) for key in sheets]
        result = join_sheets(name, title, layouts)
        lineage = [{'name': item['name'], 'sha256': item['edit_sha256']} for item in layouts]
        return self._save(result, {'kind': 'compilation', 'parts': lineage})

    def crop(self, source, name, first, width):
        layout = self.get(source)
        new = grid_crop(layout, name, first, width)
        return self._save(new, {'kind': 'crop', 'name': source, 'sha256': layout['edit_sha256'],
                                'first': first, 'width': width})

    def condense(self, source, name):
        layout = self.get(source)
        merged = condense_sheet(layout, name)
        return self._save(merged, {'kind': 'condense', 'name': source, 'sha256': layout['edit_sha256']})

    def color_mask(self, name, color):
        layout = self.get(name)
        return {'sheet': name, 'color': color, 'frames': color_proofs(layout, color)}

    def lineage(self, name):
        return {'name': name, 'edit_sha256': self.get(name)['edit_sha256'], 'source': self.get(name)['made_from']}

    def repaint(self, prior, new_name, frame, supplied):
        source = self.get(prior)
        edited = trace_replacement(source, new_name, frame, supplied)
        return self._save(edited, {'kind': 'manual-repaint', 'name': prior, 'frame': frame, 'sha256': source['edit_sha256']})

    def technical_plate(self, name):
        layout = self.get(name)
        head = f"{layout['name']} {layout['width']}x{len(layout['frames'])}"
        lines = [head]
        for number, frame in enumerate(layout['frames'], 1):
            cells = ' '.join(str(color) for color in frame['colors'])
            lines.append(f"{number:03d}｜{cells}｜{frame['name']}")
        return {'sheet': name, 'plate': '\n'.join(lines) + '\n'}
