from ..cartridge import PrintCounter
from ..shelf import Refusal, integer, label, slug
from .lamp import attach, detach, expose, first_light, lamp_panel, photometer, playback_text, sequence, visible_delta

AREA = 'projection'


class ProjectionBooth:
    def __init__(self, shelf):
        self.shelf = shelf
        self.cards = PrintCounter(shelf)

    def _read(self, name):
        slug(name)
        self.cards.display(name)
        state = self.shelf.read(AREA, name, optional=True) or first_light(name)
        state.setdefault('actions', {})
        return state

    def mount(self, name, exhibit):
        state = self._read(name)
        card = self.cards.inspect(exhibit)
        if card['screen'] != name:
            raise Refusal('screen', 'card has a different screen')
        next_state = attach(state, card)
        return lamp_panel(self._save(state, next_state))

    def _save(self, state, next_state):
        if next_state != state:
            self.shelf.put(AREA, next_state['device'], next_state)
        return next_state

    def unmount(self, name, exhibit):
        state = self._read(name)
        return lamp_panel(self._save(state, detach(state, slug(exhibit))))

    def advance(self, name, action=None):
        state = self._read(name)
        if action is not None:
            action = label(action, 64)
            if action in state['actions']:
                return state['actions'][action]
        card = self._mounted_card(state)
        next_state, report = expose(state, card)
        if action is not None:
            next_state = {**next_state, 'actions': {**next_state['actions'], action: report}}
        self._save(state, next_state)
        return report

    def _mounted_card(self, state):
        mounted = state['mounted']
        if not mounted:
            raise Refusal('mounted', 'load an exhibit card first')
        card = self.cards.inspect(mounted['exhibit'])
        if card['card_sha256'] != mounted['sha256']:
            raise Refusal('integrity', 'mounted card has changed in the catalogue')
        return card

    def panel(self, name):
        return lamp_panel(self._read(name))

    def history(self, name, after, limit):
        return sequence(self._read(name), after, limit)

    def receipt(self, name, number):
        past = self._read(name)['history']
        index = integer(number, 1, 2**31 - 1) - 1
        if index >= len(past):
            raise Refusal('missing', 'display receipt has not been written')
        return past[index]

    def remaining(self, name):
        state = self._read(name)
        card = self._mounted_card(state)
        return {'device': name, 'exhibit': card['exhibit'], 'frames_left': len(card['frames']) - state['next'],
                'width': card['width'], 'slots_used': card['used']}

    def registers(self):
        return [self.panel(name) for name in self.shelf.names(AREA)]

    def cycle_report(self, name, cycle):
        integer(cycle, 1, 2**31 - 1)
        records = [entry for entry in self._read(name)['history'] if entry['cycle'] == cycle]
        if not records:
            raise Refusal('missing', 'that mounting has no display receipts')
        return {'screen': name, 'cycle': cycle, 'exhibit': records[0]['exhibit'],
                'frames': [entry['name'] for entry in records], 'distinct_images': len({r['pixel_sha256'] for r in records})}

    def changed(self, device, first, second):
        a = self.receipt(device, first)
        b = self.receipt(device, second)
        return {'device': device, 'receipts': [first, second], 'changes': visible_delta(a, b)}

    def text_log(self, device, after, limit):
        history = self.history(device, after, limit)
        return {'next': history['next'], 'device': device, 'log': playback_text(history['entries'])}

    def measure_light(self, device, cycle, low, high):
        slug(device)
        cycle = integer(cycle, 1, 2**31 - 1)
        snapshots = [record for record in self._read(device)['history'] if record['cycle'] == cycle]
        if not snapshots:
            raise Refusal('missing', 'no light has been recorded in that mounting')
        width = snapshots[0]['width']
        left = integer(low, 0, width - 1)
        right = integer(high, left + 1, width)
        return {'device': device, 'cycle': cycle, 'band': [left, right], **photometer(snapshots, left, right)}

    def cycle_entries(self, screen, cycle):
        integer(cycle, 1, 2**31 - 1)
        return [entry for entry in self._read(screen)['history'] if entry['cycle'] == cycle]
