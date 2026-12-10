import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sandglass.gateway import listener
from staging import GalleryCase, load_tape


class TestGateway(GalleryCase):
    def setUp(self):
        super().setUp()
        self.service = listener(self.desk, '127.0.0.1', 0)
        self.thread = threading.Thread(target=self.service.serve_forever, kwargs={'poll_interval': 0.005}, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.origin = 'http://127.0.0.1:' + str(self.service.server_address[1])

    def stop(self):
        self.service.shutdown()
        self.service.server_close()
        self.thread.join(timeout=2)

    def fetch(self, route, values=None):
        raw = json.dumps(values).encode() if values is not None else None
        with urlopen(Request(self.origin + route, raw), timeout=2) as reply:
            return json.load(reply)

    def test_health_map_and_binary_ingress_through_same_counter(self):
        self.assertTrue(self.fetch('/healthz')['ready'])
        self.assertIn('/api/advance', self.fetch('/routes'))
        raw = load_tape()
        report = self.fetch('/api/import', [{'name': 'over-wire', 'pieces': [f'{n:02x}' for n in raw]}])
        self.assertEqual(report['state'], 'verified')
        full = self.fetch('/api/raw', ['over-wire', 0, len(raw)])
        self.assertEqual(full['bytes'], raw.hex())

    def test_bad_arguments_do_not_register_any_device(self):
        with self.assertRaises(HTTPError) as rejected:
            self.fetch('/api/screen', ['glass', 'extra'])
        with rejected.exception as error:
            self.assertEqual(error.code, 422)
            self.assertEqual(json.load(error)['error'], 'arguments')
        with self.assertRaises(HTTPError) as missing:
            self.fetch('/api/screen-profile', ['glass'])
        with missing.exception as error:
            self.assertEqual(error.code, 404)
