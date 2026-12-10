from unittest import TestCase

from sandglass.canvas import compare, compare_span, frame_chunks, inspect_cell, inventory, scan, timeline
from sandglass.language import WireError
from staging import load_tape, wire


class TestCanvas(TestCase):
    def test_cover_deposit_preserves_prior_snapshot(self):
        report = scan([load_tape()])
        before, after = report['table']['frames']
        self.assertEqual(before['cells'], [1, 2, 0, 0, 3, 0])
        self.assertEqual(after['cells'], [1, 4, 5, 0, 3, 0])
        self.assertEqual(before['visible'][1]['layer'], 1)
        self.assertEqual(after['visible'][1]['layer'], 2)
        self.assertEqual(after['visible'][3], None)

    def test_transparent_top_cell_exposes_lower_layer(self):
        report = scan([wire(b'O\x09', b'D\x00\x01\x2f', b'C', b'O\x01', b'D\x00\x01\x0f', b'C', b'F\x01a')])
        self.assertEqual(inspect_cell(report, 'a', 0)['visible']['layer'], 9)
        self.assertEqual(inspect_cell(report, 'a', 0)['color'], 2)

    def test_commands_obey_open_close_and_frame_order(self):
        for wrong in (wire(b'D\x00\x01\x2f'), wire(b'O\x01', b'C'), wire(b'O\x01', b'F\x01a'),
                      wire(b'O\x01', b'D\x00\x01\x2f', b'C', b'O\x01')):
            with self.subTest(wrong=wrong.hex()), self.assertRaises(WireError):
                scan([wrong])

    def test_timeline_tracks_real_source_ranges(self):
        raw = load_tape()
        report = scan([raw])
        changes = timeline(report, 1)
        locations = [placement['visible']['source'] for placement in changes]
        self.assertEqual([raw[low:high].hex() for low, high in locations], ['440006120030', '44010245'])
        self.assertEqual([row['color'] for row in changes], [2, 4])

    def test_same_pixel_can_change_visible_provenance(self):
        report = scan([wire(b'O\x01', b'D\x00\x01\x2f', b'C', b'F\x01a',
                            b'O\x02', b'D\x00\x01\x2f', b'C', b'F\x01b')])
        diff = compare(report, 'a', 'b')['changes']
        self.assertEqual([(entry['before'], entry['after']) for entry in diff], [(2, 2)])
        self.assertEqual([item['grids'] for item in compare_span(report, 'a', 'b')], [[]])
        self.assertEqual([layer['layer'] for layer in inventory(report)], [1, 2])

    def test_scan_strip_keeps_two_cell_tail(self):
        report = scan([load_tape()])
        parts = frame_chunks(report, '落砂', 4)
        self.assertEqual([row['colors'] for row in parts], [[1, 4, 5, 0], [3, 0]])
        self.assertEqual([row['start'] for row in parts], [0, 4])

    def test_late_invalid_named_frame_never_seals_canvas(self):
        with self.assertRaisesRegex(WireError, 'unique'):
            scan([wire(b'O\x01', b'D\x00\x01\x2f', b'C', b'F\x01a', b'F\x01a')])

    def test_erasure_rewrites_closed_layer_and_keeps_prior_frames(self):
        report = scan([load_tape('veil')])
        frames = report['table']['frames']
        self.assertEqual([row['name'] for row in frames], ['底纹', '落砂', '擦纹'])
        self.assertEqual(frames[0]['cells'], [1, 2, 0, 0, 3, 0])
        self.assertEqual(frames[1]['cells'], [1, 4, 5, 0, 3, 0])
        self.assertEqual(frames[2]['cells'], [0, 4, 5, 0, 3, 0])
        self.assertIsNone(frames[2]['visible'][0])
        self.assertEqual(frames[2]['visible'][1]['layer'], 2)
        event = [row for row in report['commands'] if row['op'] == 'R'][0]
        self.assertEqual(event['layer'], 1)
        self.assertEqual(event['data'], {'layer': 1, 'first': 0, 'size': 2, 'grids': [0, 1]})
        self.assertEqual(event['erased'], [0, 1])
        self.assertEqual(event['source'], [35, 40])

    def test_same_mask_on_swapped_target_erases_what_exists(self):
        veil = scan([load_tape('veil')])
        control = scan([load_tape('veil-control')])
        self.assertEqual(veil['table']['frames'][2]['cells'], [0, 4, 5, 0, 3, 0])
        self.assertEqual(control['table']['frames'][2]['cells'], [1, 2, 5, 0, 3, 0])
        requested = lambda report: [event['data']['grids'] for event in report['commands'] if event['op'] == 'R']
        actual = lambda report: [event['erased'] for event in report['commands'] if event['op'] == 'R']
        self.assertEqual(requested(veil), requested(control))
        self.assertEqual(actual(veil), [[0, 1]])
        self.assertEqual(actual(control), [[1]])

    def test_erasure_requires_closed_table_and_existing_layer(self):
        with self.assertRaisesRegex(WireError, 'every layer'):
            scan([wire(b'O\x01', b'D\x00\x01\x2f', b'R\x01\x00\x01\x80')])
        with self.assertRaisesRegex(WireError, 'not a prepared layer'):
            scan([wire(b'O\x01', b'D\x00\x01\x2f', b'C', b'R\x02\x00\x01\x80', b'F\x01a')])

    def test_layer_inventory_lists_erasures_with_byte_ranges(self):
        report = scan([load_tape('veil')])
        layers = inventory(report)
        self.assertEqual(layers[0]['erasures'], [{'at': [35, 40], 'grids': [0, 1], 'erased': [0, 1]}])
        self.assertNotIn('erasures', layers[1])
