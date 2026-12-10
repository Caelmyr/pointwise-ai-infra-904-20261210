from sandglass.shelf import Refusal
from staging import GalleryCase


class TestControl(GalleryCase):
    def test_early_cue_holds_the_actual_projection(self):
        self.programme()
        self.call('rehearse', 'afternoon')
        early = self.call('cue', 'afternoon', 4)
        self.assertEqual(early['state'], 'before-cue')
        self.assertIsNone(self.call('panel', 'glass')['displayed'])
        self.assertEqual(self.call('cue', 'afternoon', 5)['shown']['name'], '台前')
        self.assertEqual(self.call('cue-sheet', 'afternoon', 7)['upcoming']['frame'], '铺砂')

    def test_invalid_programme_order_and_non_monotonic_minutes(self):
        plan = self.programme()
        invalid = {key: plan[key] for key in ('screen', 'exhibit', 'stops')}
        invalid['name'] = 'after-hours'
        invalid['stops'][0]['frame'] = '铺砂'
        with self.assertRaisesRegex(Refusal, 'in order'):
            self.call('programme', invalid)
        invalid['stops'][1]['minute'] = invalid['stops'][0]['minute']
        with self.assertRaisesRegex(Refusal, 'integer'):
            self.call('programme', invalid)
        self.assertEqual(len(self.call('calendar', 'glass')), 1)

    def test_programme_witnesses_persist_across_reopen(self):
        self.programme()
        self.call('rehearse', 'afternoon')
        self.call('cue', 'afternoon', 9)
        self.call('cue', 'afternoon', 9)
        self.again()
        audit = self.call('witnessed', 'afternoon', 0, 3)
        self.assertEqual([row['scheduled_minute'] for row in audit['entries']], [5, 8])
        self.assertEqual(self.call('countdown', 'afternoon')['pending'], 1)

    def test_daily_reschedule_does_not_move_saved_programme(self):
        self.programme()
        self.call('reschedule', 'afternoon', 'next-day', 40)
        self.assertEqual([row['first_minute'] for row in self.call('calendar', 'glass')], [5, 40])
        next_window = self.call('window', 'next-day', 41, 46)['stops']
        self.assertEqual([row['minute'] for row in next_window], [43, 46])
        self.assertEqual(self.call('screen-gaps', 'next-day')['longest'], 3)

    def test_preview_stop_reads_compiled_pixels_before_loading(self):
        self.programme()
        preview = self.call('preview-stop', 'afternoon', 2)
        self.assertEqual(preview['stop']['frame'], '铺砂')
        self.assertEqual(preview['frame']['colors'], [4, 5, 3])
        self.assertIn('0008 铺砂｜两指铺砂', self.call('script', 'afternoon')['text'])
        self.assertIsNone(self.call('panel', 'glass')['mounted'])

    def test_current_mount_report_uses_the_real_receipt_index(self):
        self.programme()
        self.call('rehearse', 'afternoon')
        self.call('cue', 'afternoon', 5)
        status = self.call('status-at-lamp', 'afternoon')
        self.assertEqual(status['next_expected']['frame'], '铺砂')
        self.assertEqual([row['receipt'] for row in status['shows']], [1, None, None])
        self.call('unmount', 'glass', 'workshop')
        self.call('rehearse', 'afternoon')
        self.assertEqual([row['receipt'] for row in self.call('status-at-lamp', 'afternoon')['shows']], [None, None, None])

    def test_countdown_requires_the_correct_mounted_exhibit_to_cue(self):
        self.programme()
        self.call('issue', self.order(exhibit='different'))
        self.call('mount', 'glass', 'different')
        with self.assertRaisesRegex(Refusal, 'not loaded'):
            self.call('cue', 'afternoon', 11)
        self.assertEqual(self.call('countdown', 'afternoon')['pending'], 3)
