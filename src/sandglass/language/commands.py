from dataclasses import dataclass

from ..shelf import Refusal, label

MAGIC = b'SA1'
GRIDS = 6
HEADER_LENGTH = {'O': 1, 'D': 2, 'C': 0, 'F': 1, 'R': 3, 'S': 2}
MAX_COMMANDS = 4096


class WireError(Refusal):
    def __init__(self, offset, reason):
        super().__init__('wire', f'byte {offset}: {reason}')
        self.offset = offset
        self.reason = reason


@dataclass(frozen=True)
class Command:
    op: str
    parameters: dict
    start: int
    stop: int

    def receipt(self):
        return {'op': self.op, 'data': self.parameters, 'source': [self.start, self.stop]}


def tail_length(op, head, start):
    if op == 'D':
        first, size = head
        if not 1 <= size <= GRIDS or first + size > GRIDS:
            raise WireError(start, 'deposition extends beyond the grid')
        return (size + 1) // 2
    if op == 'F':
        size = head[0]
        if not 1 <= size <= 48:
            raise WireError(start, 'frame name requires 1..48 bytes')
        return size
    if op == 'R':
        _, first, size = head
        if not 1 <= size <= GRIDS or first + size > GRIDS:
            raise WireError(start, 'erasure extends beyond the grid')
        return (size + 7) // 8
    return 0


def unpack(op, head, tail, start):
    if op == 'O':
        if not 1 <= head[0] <= 32:
            raise WireError(start, 'layer numbers range from 1 through 32')
        return {'layer': head[0]}
    if op == 'D':
        first, size = head
        colors = [value for pair in tail for value in (pair >> 4, pair & 15)]
        if size % 2 and colors[-1] != 15:
            raise WireError(start, 'odd deposition requires F in its unused nibble')
        if any(color > 9 for color in colors[:size]):
            raise WireError(start, 'grid colors range from 0 through 9')
        return {'first': first, 'colors': colors[:size]}
    if op == 'F':
        try:
            return {'name': label(tail.decode('utf-8'), 48)}
        except (UnicodeError, Refusal) as exc:
            raise WireError(start, 'frame name must be printable UTF-8') from exc
    if op == 'R':
        layer, first, size = head
        if size % 8 and tail[-1] & (0xFF >> (size % 8)):
            raise WireError(start, 'unused mask bits must read zero')
        grids = [first + index for index in range(size)
                 if tail[index // 8] & (0x80 >> (index % 8))]
        return {'layer': layer, 'first': first, 'size': size, 'grids': grids}
    if op == 'S':
        return {'count': int.from_bytes(head, 'big')}
    return {}
