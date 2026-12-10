from concurrent.futures import ThreadPoolExecutor

from sandglass.shelf import Refusal
from staging import GalleryCase


class TestCartridge(GalleryCase):
    def test_exact_capacity_even_for_identical_bitmaps(self):
        receipt = self.issue()
        self.assertEqual((receipt['cells'], receipt['remaining']), (9, 0))
        bitmap = self.call('pixel-inventory', 'workshop')
        self.assertEqual(bitmap['distinct_bitmaps'], 2)
        self.assertEqual(bitmap['physical_cell_slots'], 9)
        self.assertEqual([frame['number'] for frame in bitmap['bitmap_uses'][-1]['frames']], [2, 3])

    def test_capacity_failure_preserves_no_issued_card(self):
        self.stock(slots=8)
        self.manual()
        self.assertEqual(self.call('estimate', self.order())['cells_needed'], 9)
        with self.assertRaisesRegex(Refusal, 'memory'):
            self.call('issue', self.order())
        self.assertEqual(self.call('cards'), [])
        self.assertEqual(self.call('headroom', 'glass', 3)['unaddressed_cells'], 2)

    def test_width_and_screen_identity_are_physical_requirements(self):
        self.stock(widths=[6])
        self.manual()
        self.assertFalse(self.call('estimate', self.order())['supported_width'])
        with self.assertRaisesRegex(Refusal, 'does not fit'):
            self.call('issue', self.order())
        self.stock('side')
        self.call('issue', self.order(screen='side'))
        self.assertEqual(self.call('fit', 'workshop', 'side')['headroom'], 0)
        self.assertEqual(self.call('screen-space', 'side')['card_counts'], 1)

    def test_issued_card_replay_binds_to_first_sheet(self):
        card = self.issue()
        self.again()
        self.assertEqual(self.call('issue', self.order()), card)
        self.manual('another', frames=[('终幕', [2, 2, 2])])
        with self.assertRaisesRegex(Refusal, 'already has'):
            self.call('issue', self.order(edit='another'))
        self.assertEqual(self.call('docket', 'workshop'), card)

    def test_card_payload_contains_real_color_words_and_ordinals(self):
        issued = self.issue()
        dumped = self.call('card-payload', 'workshop')['text'].splitlines()
        self.assertEqual(dumped[0], f'PXL1 3 3 {issued["sha256"]}')
        self.assertEqual([row.split()[:2] for row in dumped[1:]], [['001', '103'], ['002', '453'], ['003', '453']])
        self.assertEqual(self.call('card-frame', 'workshop', 2)['name'], '铺砂')

    def test_payload_digest_blocks_detached_edits_to_storage(self):
        self.issue()
        path = self.home / 'exhibits' / 'workshop.json'
        path.write_text(path.read_text().replace('铺砂', '毁改'))
        with self.assertRaisesRegex(Refusal, 'does not match'):
            self.call('card-frames', 'workshop')

    def test_competing_authorizations_pin_one_real_card(self):
        self.stock()
        self.manual()
        self.manual('detail', 6, [('终幕', [1, 4, 2, 0, 3, 0])])

        def try_issue(source):
            try:
                return self.call('issue', self.order(edit=source))['cells']
            except Refusal as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = set(pool.map(try_issue, ['cut', 'detail']))
        self.assertIn('issued', outcomes)
        self.assertEqual(len(self.call('cards')), 1)
        issued = self.call('docket', 'workshop')
        self.assertIn(issued['cells'], outcomes)

    def test_veil_freeze_and_quick_options_both_fit_nine_slots(self):
        self.capture('veil', 'veil')
        self.call('extract', 'veil', 'veil-full', ['底纹', '落砂', '擦纹'])
        self.call('extract', 'veil', 'veil-still', ['擦纹'])
        self.call('condense', 'veil-full', 'veil-quick')
        self.stock()
        order = {'exhibit': 'veil-show', 'screen': 'glass', 'edit': 'veil-still', 'card': 'veil-card'}
        freeze = self.call('estimate', order)
        quick = self.call('estimate', {**order, 'edit': 'veil-quick'})
        self.assertEqual((freeze['cells_needed'], quick['cells_needed']), (6, 9))
        self.assertTrue(freeze['supported_width'] and quick['supported_width'])
        ticket = self.call('issue', {**order, 'edit': 'veil-quick'})
        self.assertEqual((ticket['width'], ticket['cells'], ticket['remaining']), (3, 9, 0))
        self.assertEqual([frame['name'] for frame in ticket['frames']], ['底纹', '落砂', '擦纹'])
        colors = [frame['colors'] for frame in self.call('card-frames', 'veil-show')['frames']]
        self.assertEqual(colors, [[2, 0, 3], [4, 5, 3], [4, 5, 3]])
