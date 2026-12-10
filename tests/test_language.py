from unittest import TestCase

from sandglass.language import TapeReader, WireError, decode
from sandglass.trials import verify_fragments
from staging import load_tape, wire


class TestLanguage(TestCase):
    def test_cut_everywhere_with_stable_utf8_ranges(self):
        raw = load_tape()
        reference = decode([raw])
        for offset in range(len(raw) + 1):
            self.assertEqual(decode([raw[:offset], b'', raw[offset:]]), reference)
        self.assertEqual(decode(bytes([n]) for n in raw), reference)
        named = [command for command in reference if command.op == 'F']
        self.assertEqual([raw[row.start + 2:row.stop].decode() for row in named], ['底纹', '落砂'])
        self.assertEqual(reference[-1].stop, len(raw))

    def test_octets_in_utf8_payload_are_not_commands(self):
        reader = TapeReader()
        first = b'SA1F\x03\xe6'
        self.assertEqual(reader.feed(first), [])
        self.assertEqual(reader.position()['pending_bytes'], 2)
        emitted = reader.feed(b'\xb2\x99')
        self.assertEqual(emitted[0].parameters['name'], '沙')
        self.assertEqual(reader.position()['phase'], 'opcode')
        self.assertEqual(reader.feed(b'S\x00\x01')[0].parameters['count'], 1)
        self.assertEqual(reader.end(), 11)

    def test_unused_nibble_is_validated_for_odd_deposition(self):
        correct = decode([wire(b'D\x02\x03\x12\x3f')])
        self.assertEqual(correct[0].parameters, {'first': 2, 'colors': [1, 2, 3]})
        with self.assertRaisesRegex(WireError, 'byte 3.*unused nibble'):
            decode([wire(b'D\x02\x03\x12\x30')])

    def test_invalid_name_never_becomes_replacement_character(self):
        with self.assertRaisesRegex(WireError, 'byte 3.*printable UTF-8'):
            decode([wire(b'F\x02\xe6\xb2')])

    def test_wrong_seal_wrong_magic_and_post_seal_bytes(self):
        raw = load_tape()
        with self.assertRaisesRegex(WireError, 'seal differs'):
            decode([raw[:-1], b'\x7f'])
        with self.assertRaisesRegex(WireError, f'byte {len(raw)}.*after'):
            decode([raw, b'C'])
        with self.assertRaisesRegex(WireError, 'byte 1.*signature'):
            decode([b'SS1C'])

    def test_incompatible_header_does_not_read_past_bad_boundary(self):
        reader = TapeReader()
        reader.feed(b'SA1D\x05')
        with self.assertRaisesRegex(WireError, 'byte 3.*beyond'):
            reader.feed(b'\x02\x44C')
        offset = reader.offset
        with self.assertRaisesRegex(WireError, 'byte 3.*beyond'):
            reader.feed(b'S\x00\x00')
        self.assertEqual(reader.offset, offset)

    def test_repeatable_fragment_replay_includes_partial_seal(self):
        first = verify_fragments(24, 721)
        self.assertEqual(verify_fragments(24, 721), first)
        self.assertIn('before seal', first['truncated']['reason'])

    def test_incomplete_opcode_reports_the_consumed_offset(self):
        reader = TapeReader()
        data = b'SA1O'
        reader.feed(data)
        self.assertEqual(reader.position()['phase'], 'header')
        with self.assertRaisesRegex(WireError, 'byte 4: tape ended in header'):
            reader.end()
        self.assertEqual(reader.feed(b'\x03')[0].stop, 5)

    def test_erasure_mask_reads_msb_first_and_counts_toward_seal(self):
        commands = decode([wire(b'R\x02\x01\x05\xa8')])
        self.assertEqual(commands[0].parameters, {'layer': 2, 'first': 1, 'size': 5, 'grids': [1, 3, 5]})
        self.assertEqual((commands[0].start, commands[0].stop), (3, 8))
        self.assertEqual(commands[1].parameters['count'], 1)

    def test_erasure_mask_rejects_unused_bits_and_overflow(self):
        with self.assertRaisesRegex(WireError, 'byte 3.*unused mask bits'):
            decode([wire(b'R\x01\x00\x02\xc1')])
        with self.assertRaisesRegex(WireError, 'byte 3.*beyond the grid'):
            decode([wire(b'R\x01\x05\x02\xc0')])
        with self.assertRaisesRegex(WireError, 'byte 3.*beyond the grid'):
            decode([wire(b'R\x01\x00\x00')])

    def test_erasure_command_survives_single_byte_feeds(self):
        raw = load_tape('veil')
        reference = decode([raw])
        self.assertEqual(decode(bytes([n]) for n in raw), reference)
        erasures = [command for command in reference if command.op == 'R']
        self.assertEqual(len(erasures), 1)
        self.assertEqual(erasures[0].parameters['grids'], [0, 1])
        self.assertEqual(raw[erasures[0].start:erasures[0].stop].hex(), '52010002c0')
