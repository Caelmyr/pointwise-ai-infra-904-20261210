from ..editor import FrameDesk
from ..shelf import Refusal, integer, slug
from .contracts import commission, compile_card, export_pxl, inventory, posted, rendition, screen, support, validate_card

DISPLAYS = 'displays'
EXHIBITS = 'exhibits'


class PrintCounter:
    def __init__(self, shelf):
        self.shelf = shelf
        self.frames = FrameDesk(shelf)

    def configure(self, raw):
        rules = screen(raw)
        return self.shelf.immutable(DISPLAYS, rules['name'], rules)

    def display(self, name):
        return self.shelf.read(DISPLAYS, name)

    def estimate(self, raw):
        request = commission(raw)
        edit = self.frames.get(request['edit'])
        device = self.display(request['screen'])
        needed = len(edit['frames']) * edit['width']
        return {'exhibit': request['exhibit'], 'cells_needed': needed, 'cell_capacity': device['slots'],
                'supported_width': edit['width'] in device['supported_widths'], 'frames': len(edit['frames'])}

    def issue(self, raw):
        request = commission(raw)
        filename = request['exhibit']
        prior = self.shelf.read(EXHIBITS, filename, optional=True)
        if prior is not None:
            registered = {name: prior[name] for name in request}
            if registered != request:
                raise Refusal('issued', 'this exhibit already has a different presentation card')
            return posted(validate_card(prior, self.display(request['screen'])))
        template = self.frames.get(request['edit'])
        device = self.display(request['screen'])
        card = compile_card(request, template, device)
        self.shelf.immutable(EXHIBITS, filename, card)
        return posted(card)

    def inspect(self, exhibit):
        data = self.shelf.read(EXHIBITS, slug(exhibit))
        return validate_card(data, self.display(data['screen']))

    def docket(self, exhibit):
        return posted(self.inspect(exhibit))

    def catalog(self, display=None):
        if display is not None:
            self.display(display)
        cards = []
        for exhibit in self.shelf.names(EXHIBITS):
            card = self.inspect(exhibit)
            if display is None or card['screen'] == display:
                cards.append(posted(card))
        return cards

    def screen_space(self, display):
        profile = self.display(display)
        issued = self.catalog(display)
        return {'screen': display, 'configured_slots': profile['slots'],
                'widths': profile['supported_widths'], 'card_counts': len(issued),
                'largest_issued': max((item['cells'] for item in issued), default=0)}

    def to_frames(self, exhibit):
        card = self.inspect(exhibit)
        return {'exhibit': exhibit, 'width': card['width'], 'frames': card['frames'], 'hash': card['card_sha256']}

    def payload(self, exhibit):
        return {'exhibit': exhibit, 'text': export_pxl(self.inspect(exhibit))}

    def fit(self, exhibit, device):
        card = self.inspect(exhibit)
        return {'card': card['card'], **support(self.display(device), device, card)}

    def pixel_inventory(self, exhibit):
        return inventory(self.inspect(exhibit))

    def headroom(self, device, width):
        profile = self.display(device)
        width = integer(width, 1, 6)
        if width not in profile['supported_widths']:
            raise Refusal('width', 'screen cannot display this grid')
        return {'screen': device, 'width': width, 'full_frames': profile['slots'] // width,
                'unaddressed_cells': profile['slots'] % width}

    def film_cell(self, exhibit, number):
        return rendition(self.inspect(exhibit), number)
