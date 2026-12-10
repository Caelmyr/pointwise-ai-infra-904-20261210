from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sandglass.service import Counter

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures'


def load_tape(name='intro'):
    return (FIXTURES / f'{name}.sa1').read_bytes()


def wire(*commands):
    return b'SA1' + b''.join(commands) + b'S' + len(commands).to_bytes(2, 'big')


class GalleryCase(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.desk = Counter(self.home)

    def again(self):
        self.desk = Counter(self.home)

    def call(self, operation, *args):
        return self.desk.command(operation, list(args))

    def stock(self, name='glass', slots=9, widths=None):
        return self.call('screen', {'name': name, 'slots': slots, 'supported_widths': widths or [3, 6]})

    def manual(self, name='cut', width=3, frames=None):
        default = [('台前', [1, 0, 3]), ('铺砂', [4, 5, 3]), ('收砂', [4, 5, 3])]
        return self.call('edit', {'name': name, 'label': '沙画课', 'width': width,
                                  'frames': [{'name': title, 'colors': data} for title, data in (frames or default)]})

    def order(self, exhibit='workshop', screen='glass', edit='cut'):
        return {'exhibit': exhibit, 'screen': screen, 'edit': edit, 'card': 'gallery-card'}

    def issue(self):
        self.stock()
        self.manual()
        return self.call('issue', self.order())

    def capture(self, name='original', filename='intro', chunks=None):
        pieces = chunks if chunks is not None else [load_tape(filename).hex()]
        return self.call('import', {'name': name, 'pieces': pieces})

    def programme(self):
        self.issue()
        data = {'name': 'afternoon', 'screen': 'glass', 'exhibit': 'workshop', 'stops': [
            {'minute': minute, 'frame': title, 'note': note} for minute, title, note in [
                (5, '台前', '玻璃台底色'), (8, '铺砂', '两指铺砂'), (11, '收砂', '保留上层')]]}
        return self.call('programme', data)
