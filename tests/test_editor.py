from sandglass.shelf import Refusal
from staging import GalleryCase


class TestEditor(GalleryCase):
    def test_extract_carries_origin_and_preserves_caller_order(self):
        original = self.capture()
        edited = self.call('extract', 'original', 'cut', ['落砂', '底纹'])
        self.assertEqual([frame['name'] for frame in edited['frames']], ['落砂', '底纹'])
        self.assertEqual(edited['made_from']['sha256'], original['tape_sha256'])
        self.assertEqual(edited['frames'][0]['colors'], [1, 4, 5, 0, 3, 0])

    def test_equal_colors_keep_distinct_lecture_frames(self):
        edited = self.manual()
        self.assertEqual(edited['frames'][1]['pixel_sha256'], edited['frames'][2]['pixel_sha256'])
        self.assertEqual(self.call('changes', 'cut', '铺砂', '收砂')['deltas'], [])
        self.assertEqual(self.call('edit-plan', 'cut')['slots'], 9)
        self.assertEqual([item['name'] for item in self.call('proof', 'cut')['frames']], ['台前', '铺砂', '收砂'])

    def test_duplicate_frame_names_and_bool_colors_rejected(self):
        with self.assertRaisesRegex(Refusal, 'distinct'):
            self.manual(frames=[('台前', [0, 1, 2]), ('台前', [2, 1, 0])])
        with self.assertRaisesRegex(Refusal, 'integer'):
            self.manual(frames=[('台前', [0, 1, False])])
        self.assertEqual(self.call('edits'), [])

    def test_crop_and_repaint_keep_retained_material_separate(self):
        self.manual()
        cropped = self.call('crop', 'cut', 'detail', 1, 2)
        self.assertEqual(cropped['frames'][1]['colors'], [5, 3])
        repainted = self.call('repaint', 'detail', 'tinted', '铺砂', [2, 8])
        self.assertEqual(repainted['frames'][1]['colors'], [2, 8])
        self.assertEqual(self.call('edit-frame', 'detail', '铺砂')['colors'], [5, 3])
        self.assertEqual(self.call('lineage', 'tinted')['source']['sha256'], cropped['edit_sha256'])

    def test_join_rejects_incompatible_hardware_layouts(self):
        self.manual()
        self.manual('mini', 2, [('初沙', [2, 1])])
        with self.assertRaisesRegex(Refusal, 'same grid'):
            self.call('join', 'wide', '片组', ['cut', 'mini'])
        self.manual('last', 3, [('手迹', [1, 1, 1])])
        result = self.call('join', 'wide', '片组', ['cut', 'last'])
        self.assertEqual([p['name'] for p in result['made_from']['parts']], ['cut', 'last'])
        self.assertEqual(result['frames'][-1]['name'], '手迹')

    def test_renaming_does_not_overwrite_an_existing_layout(self):
        self.manual()
        changed = self.call('rename', 'cut', 'retitled', {'收砂': '收台'})
        self.again()
        self.assertEqual(self.call('edit-frame', 'retitled', '收台'), {'sheet': 'retitled', **changed['frames'][2]})
        self.assertEqual(self.call('edit-frame', 'cut', '收砂')['colors'], changed['frames'][2]['colors'])

    def test_technical_plate_and_color_mask_use_current_grid(self):
        self.manual()
        self.assertIn('002｜4 5 3｜铺砂', self.call('edit-plate', 'cut')['plate'])
        mask = self.call('color-mask', 'cut', 5)['frames']
        self.assertEqual([row['slots'] for row in mask], [[], [1], [1]])

    def test_condense_pairs_grids_by_larger_color(self):
        self.capture('veil', 'veil')
        self.call('extract', 'veil', 'full', ['底纹', '落砂', '擦纹'])
        quick = self.call('condense', 'full', 'quick')
        self.assertEqual(quick['width'], 3)
        self.assertEqual([frame['colors'] for frame in quick['frames']],
                         [[2, 0, 3], [4, 5, 3], [4, 5, 3]])
        self.assertEqual(quick['made_from']['kind'], 'condense')
        self.assertEqual(self.call('lineage', 'quick')['source']['name'], 'full')

    def test_condense_rejects_odd_width(self):
        self.manual()
        with self.assertRaisesRegex(Refusal, 'even'):
            self.call('condense', 'cut', 'half')
