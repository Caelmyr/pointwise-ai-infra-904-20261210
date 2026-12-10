from sandglass.shelf import Refusal
from staging import GalleryCase


class TestProjector(GalleryCase):
    def test_mount_preview_restart_preserves_actual_next_frame(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        first = self.call('advance', 'glass')['shown']
        self.again()
        self.assertEqual(self.call('panel', 'glass')['displayed'], first)
        second = self.call('advance', 'glass')['shown']
        self.assertEqual(second['number'], 2)
        self.assertEqual(self.call('receipt', 'glass', 1), first)
        self.assertEqual(self.call('remaining', 'glass')['frames_left'], 1)

    def test_same_bitmap_keeps_two_separate_receipts(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        first, second, third = [self.call('advance', 'glass')['shown'] for _ in range(3)]
        self.assertEqual(second['pixel_sha256'], third['pixel_sha256'])
        self.assertNotEqual(second['name'], third['name'])
        self.assertEqual([row['record'] for row in (first, second, third)], [1, 2, 3])
        self.assertEqual(self.call('screen-change', 'glass', 2, 3)['changes'], [])
        self.assertEqual(self.call('cycle-report', 'glass', 1)['distinct_images'], 2)

    def test_end_of_card_does_not_create_a_synthetic_receipt(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        for _ in range(3):
            self.call('advance', 'glass')
        self.assertEqual(self.call('advance', 'glass')['state'], 'end-of-card')
        self.again()
        self.assertEqual([row['name'] for row in self.call('history', 'glass', 0, 5)['entries']], ['台前', '铺砂', '收砂'])

    def test_remount_opens_new_cycle_with_independent_first_frame(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        self.call('advance', 'glass')
        self.assertEqual(self.call('mount', 'glass', 'workshop')['next'], 1)
        self.call('unmount', 'glass', 'workshop')
        self.assertIsNone(self.call('panel', 'glass')['displayed'])
        self.call('mount', 'glass', 'workshop')
        self.assertEqual(self.call('advance', 'glass')['shown']['cycle'], 2)
        self.assertEqual(self.call('receipt', 'glass', 1)['cycle'], 1)
        with self.assertRaisesRegex(Refusal, 'one mounting'):
            self.call('screen-change', 'glass', 1, 2)

    def test_wrong_display_cannot_receive_card(self):
        self.issue()
        self.stock(name='side')
        with self.assertRaisesRegex(Refusal, 'different screen'):
            self.call('mount', 'side', 'workshop')
        with self.assertRaisesRegex(Refusal, 'first'):
            self.call('advance', 'side')
        self.assertIsNone(self.call('panel', 'side')['mounted'])

    def test_tail_of_print_log_and_light_levels(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        for _ in range(3):
            self.call('advance', 'glass')
        page = self.call('print-log', 'glass', 1, 1)
        self.assertEqual(page['next'], 2)
        self.assertTrue(page['log'].endswith('453 铺砂\n'))
        light = self.call('photometer', 'glass', 1, 1, 3)
        self.assertEqual([row['samples'] for row in light['bands']], [1, 3, 2])

    def test_wrong_unmount_identity_keeps_current_pixels(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        first = self.call('advance', 'glass')['shown']
        with self.assertRaisesRegex(Refusal, 'different exhibit'):
            self.call('unmount', 'glass', 'elsewhere')
        self.assertEqual(self.call('panel', 'glass')['displayed'], first)

    def test_action_replay_returns_first_receipt_after_restart(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        first = self.call('advance', 'glass', 'take-0001')
        self.again()
        replay = self.call('advance', 'glass', 'take-0001')
        self.assertEqual(replay, first)
        self.assertEqual(len(self.call('history', 'glass', 0, 10)['entries']), 1)
        self.assertEqual(self.call('panel', 'glass')['next'], 1)
        second = self.call('advance', 'glass', 'take-0002')
        self.assertEqual((second['shown']['number'], second['shown']['record']), (2, 2))

    def test_same_color_frames_replay_by_action_not_color(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        self.call('advance', 'glass', 'take-0001')
        second = self.call('advance', 'glass', 'take-0002')
        third = self.call('advance', 'glass', 'take-0003')
        self.assertEqual(second['shown']['pixels'], third['shown']['pixels'])
        self.assertNotEqual(second['shown']['name'], third['shown']['name'])
        self.again()
        replay = self.call('advance', 'glass', 'take-0002')
        self.assertEqual(replay, second)
        self.assertEqual((replay['shown']['record'], replay['shown']['name']), (2, '铺砂'))
        self.assertEqual(len(self.call('history', 'glass', 0, 10)['entries']), 3)
        end = self.call('advance', 'glass', 'take-0004')
        self.assertEqual(end['state'], 'end-of-card')
        self.again()
        self.assertEqual(self.call('advance', 'glass', 'take-0004'), end)
        self.assertEqual(len(self.call('history', 'glass', 0, 10)['entries']), 3)

    def test_action_label_is_validated_before_mounting_check(self):
        self.issue()
        self.call('mount', 'glass', 'workshop')
        with self.assertRaisesRegex(Refusal, 'label'):
            self.call('advance', 'glass', '')
        self.assertIsNone(self.call('panel', 'glass')['displayed'])

    def test_veil_quick_view_card_plays_three_frames_on_nine_slots(self):
        self.capture('veil', 'veil')
        self.call('extract', 'veil', 'veil-full', ['底纹', '落砂', '擦纹'])
        self.call('condense', 'veil-full', 'veil-quick')
        self.stock()
        ticket = self.call('issue', {'exhibit': 'veil-show', 'screen': 'glass',
                                     'edit': 'veil-quick', 'card': 'veil-card'})
        self.assertEqual((ticket['width'], ticket['cells']), (3, 9))
        self.call('mount', 'glass', 'veil-show')
        shown = [self.call('advance', 'glass', f'take-000{n}')['shown'] for n in (1, 2, 3)]
        self.assertEqual([row['pixels'] for row in shown], [[2, 0, 3], [4, 5, 3], [4, 5, 3]])
        self.assertEqual([row['number'] for row in shown], [1, 2, 3])
        self.assertEqual(self.call('advance', 'glass', 'take-0004')['state'], 'end-of-card')
