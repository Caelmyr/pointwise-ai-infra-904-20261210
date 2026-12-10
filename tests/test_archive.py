import hashlib

from sandglass.shelf import Refusal
from staging import GalleryCase, load_tape


class TestArchive(GalleryCase):
    def test_same_raw_tape_is_idempotent_when_chunks_change(self):
        clean = self.capture()
        raw = load_tape()
        self.again()
        reshaped = self.capture(chunks=[f'{byte:02x}' for byte in raw])
        self.assertEqual(reshaped, clean)
        self.assertEqual(self.call('tapes'), [{k: clean[k] for k in ('name', 'state', 'length', 'tape_sha256')}])

    def test_malformed_tape_can_be_retrieved_but_not_extracted(self):
        torn = load_tape()[:-1]
        report = self.capture(chunks=[torn.hex()])
        self.assertEqual((report['state'], report['error']['offset']), ('denied', len(torn)))
        self.assertEqual(self.call('raw', 'original', 0, len(torn))['bytes'], torn.hex())
        with self.assertRaisesRegex(Refusal, 'quarantined'):
            self.call('extract', 'original', 'cut', ['底纹'])

    def test_malformed_hex_has_no_durable_entry(self):
        with self.assertRaisesRegex(Refusal, 'hexadecimal'):
            self.capture(chunks=['53xx'])
        self.assertEqual(self.call('tapes'), [])

    def test_conflicting_tape_does_not_modify_audit(self):
        primary = self.capture()
        bad = load_tape() + b'x'
        with self.assertRaisesRegex(Refusal, 'different contents'):
            self.capture(chunks=[bad.hex()])
        self.again()
        self.assertEqual(self.call('scan', 'original'), primary)

    def test_raw_slice_matches_bytes_and_digest_in_report(self):
        raw = load_tape()
        self.capture()
        suspect = self.call('command', 'original', 8)
        begin, end = suspect['wire']['source']
        self.assertEqual(raw[begin:end], bytes.fromhex(suspect['wire']['bytes']))
        self.assertEqual(suspect['wire']['sha256'], hashlib.sha256(raw[begin:end]).hexdigest())
        self.assertEqual(suspect['command']['data']['name'], '落砂')
        self.assertIn(suspect['wire'], self.call('frame-source', 'original', '落砂')['evidence'])

    def test_repackaging_order_and_short_tail(self):
        self.capture()
        raw = load_tape()
        outputs = self.call('repackage', 'original', [1, 3, len(raw) - 1])['pieces']
        self.assertEqual([len(bytes.fromhex(row['bytes'])) for row in outputs], [1, 2, len(raw) - 4, 1])
        self.assertEqual(b''.join(bytes.fromhex(row['bytes']) for row in outputs), raw)
        with self.assertRaisesRegex(Refusal, 'integer'):
            self.call('repackage', 'original', [3, 3])

    def test_browse_from_last_photograph_and_get_evidence(self):
        self.capture()
        last = self.call('storyboard', 'original', 2, 4)
        self.assertEqual(last['total'], 2)
        self.assertIsNone(last['next'])
        self.assertEqual(last['frames'][0]['name'], '落砂')
        self.assertEqual(self.call('trace', 'original', '落砂', 1)['visible']['layer'], 2)

    def test_veil_tapes_import_identically_across_chunkings(self):
        for name in ('veil', 'veil-control'):
            raw = load_tape(name)
            whole = self.capture(name, name)
            self.assertEqual(whole['state'], 'verified')
            self.again()
            singles = self.capture(name, name, chunks=[f'{n:02x}' for n in raw])
            uneven = self.capture(name, name, chunks=[raw[:36].hex(), raw[36:43].hex(), raw[43:].hex()])
            self.assertEqual(singles, whole)
            self.assertEqual(uneven, whole)

    def test_veil_erasure_is_reviewable_from_archive(self):
        self.capture('veil', 'veil')
        event = self.call('command', 'veil', 9)
        self.assertEqual(event['command']['op'], 'R')
        self.assertEqual(event['command']['erased'], [0, 1])
        self.assertEqual(event['wire']['bytes'], '52010002c0')
        layers = self.call('layers', 'veil')['layers']
        self.assertEqual(layers[0]['erasures'][0]['at'], [35, 40])

    def test_swapped_target_layer_changes_screen_and_sources(self):
        self.capture('veil', 'veil')
        self.capture('veil-control', 'veil-control')
        veil_last = self.call('storyboard', 'veil', 3, 1)['frames'][0]
        control_last = self.call('storyboard', 'veil-control', 3, 1)['frames'][0]
        self.assertEqual(veil_last['cells'], [0, 4, 5, 0, 3, 0])
        self.assertEqual(control_last['cells'], [1, 2, 5, 0, 3, 0])
        self.assertIsNone(veil_last['visible'][0])
        self.assertEqual(control_last['visible'][0]['layer'], 1)
        self.assertEqual(veil_last['visible'][1]['layer'], 2)
        self.assertEqual(control_last['visible'][1]['layer'], 1)

    def test_incomplete_or_dangling_erasure_never_issues_a_card(self):
        raw = load_tape('veil')
        torn = self.capture('torn', chunks=[raw[:-1].hex()])
        self.assertEqual(torn['state'], 'denied')
        dangling = raw[:36] + b'\x07' + raw[37:]
        bad = self.capture('bad-target', chunks=[dangling.hex()])
        self.assertEqual(bad['state'], 'denied')
        self.assertEqual(bad['error']['offset'], 35)
        with self.assertRaisesRegex(Refusal, 'quarantined'):
            self.call('extract', 'bad-target', 'nope', ['擦纹'])
