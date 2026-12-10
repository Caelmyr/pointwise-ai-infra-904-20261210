import random
import time
import tracemalloc

from .archive import upload
from .canvas import scan
from .language import WireError
from .shelf import Refusal


def iterate(desk, filename, step):
    filed = desk.command('import', [upload('opening-tape', filename, step)])
    if filed['state'] != 'verified':
        return filed
    names = [frame['name'] for frame in filed['table']['frames']]
    desk.command('extract', ['opening-tape', 'opening-cut', names])
    desk.command('screen', [{'name': 'glass', 'slots': 12, 'supported_widths': [3, 6]}])
    ticket = desk.command('issue', [{'exhibit': 'opening', 'screen': 'glass', 'edit': 'opening-cut', 'card': 'day-one'}])
    desk.command('programme', [{'name': 'morning', 'screen': 'glass', 'exhibit': 'opening', 'stops': [
        {'minute': minute, 'frame': name, 'note': '展示铺砂阶段'} for minute, name in enumerate(names, 1)]}])
    desk.command('rehearse', ['morning'])
    panel = desk.command('panel', ['glass'])
    for minute in range(panel['next'] + 1, 1 + len(names)):
        desk.command('cue', ['morning', minute])
    return {'tape': {'state': filed['state'], 'bytes': filed['length'], 'commands': len(filed['commands'])},
            'card': ticket, 'view': desk.command('panel', ['glass']), 'history': desk.command('history', ['glass', 0, 128])}


def capture(strokes):
    piece = b'D\x00\x05\x12\x03\x6f'
    title = '沙纹'.encode()
    return b'SA1O\x01' + piece * strokes + b'CF' + bytes([len(title)]) + title + b'S' + (strokes + 3).to_bytes(2, 'big')


def chunks(data, uniform):
    return (data[begin:begin + uniform] for begin in range(0, len(data), uniform))


def profile(rounds, strokes):
    wire = capture(strokes)
    samples = []
    tracemalloc.start()
    try:
        total = time.perf_counter()
        for _ in range(rounds):
            start = time.perf_counter_ns()
            observed = scan(chunks(wire, 7))
            samples.append(time.perf_counter_ns() - start)
            if len(observed['commands']) != strokes + 4:
                raise Refusal('measure', 'the scan dropped deposition commands')
        elapsed = time.perf_counter() - total
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    samples.sort()
    return {'samples': rounds, 'wire_bytes_per_scan': len(wire),
            'bytes_per_second': round(rounds * len(wire) / elapsed, 2),
            'p95_ms': round(samples[(rounds * 95 + 99) // 100 - 1] / 1_000_000, 6),
            'peak_bytes': peak, 'commands_per_scan': strokes + 4}


def error_at(parts):
    try:
        scan(parts)
    except WireError as error:
        return {'offset': error.offset, 'reason': error.reason}
    raise Refusal('fuzz', 'invalid tape was accepted')


def shuffled_blocks(data, randomizer):
    cursor = 0
    while cursor < len(data):
        size = randomizer.randrange(1, 13)
        yield data[cursor:cursor + size]
        cursor += size


def verify_fragments(trials, seed):
    generator = random.Random(seed)
    wire = capture(7)
    damaged = wire[:-1]
    expected = scan([wire])
    failure = error_at([damaged])
    for _ in range(trials):
        if scan(shuffled_blocks(wire, generator)) != expected or error_at(shuffled_blocks(damaged, generator)) != failure:
            raise Refusal('fuzz', 'scan changed across chunk boundaries')
    return {'trials': trials, 'seed': seed, 'verified_commands': len(expected['commands']),
            'last_pixel_grid': expected['table']['frames'][-1]['cells'], 'truncated': failure}
