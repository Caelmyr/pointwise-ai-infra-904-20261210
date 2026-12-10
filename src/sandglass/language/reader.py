from .commands import HEADER_LENGTH, MAGIC, MAX_COMMANDS, Command, WireError, tail_length, unpack


class TapeReader:
    def __init__(self):
        self.offset = 0
        self.count = 0
        self.phase = 'signature'
        self.start = 0
        self.op = ''
        self.head = bytearray()
        self.tail = bytearray()
        self.need = 0
        self.failure = None

    def feed(self, data):
        if self.failure:
            raise self.failure
        if not isinstance(data, bytes):
            raise TypeError('the tape reader consumes bytes')
        emitted = []
        try:
            for octet in data:
                point = self.offset
                self.offset += 1
                if self.phase == 'signature':
                    self._signature(octet, point)
                elif self.phase == 'opcode':
                    self._opcode(octet, point, emitted)
                elif self.phase == 'header':
                    self.head.append(octet)
                    if len(self.head) == self.need:
                        self._read_tail(emitted)
                elif self.phase == 'tail':
                    self.tail.append(octet)
                    if len(self.tail) == self.need:
                        self._emit(emitted)
                else:
                    raise WireError(point, 'bytes after the tape seal')
        except WireError as error:
            self.failure = error
            raise
        return emitted

    def _signature(self, octet, point):
        if octet != MAGIC[point]:
            raise WireError(point, 'invalid tape signature')
        if self.offset == len(MAGIC):
            self.phase = 'opcode'

    def _opcode(self, octet, point, emitted):
        opcode = chr(octet)
        if opcode not in HEADER_LENGTH:
            raise WireError(point, 'unrecognized tape command')
        if opcode != 'S' and self.count == MAX_COMMANDS:
            raise WireError(point, 'command limit reached before the seal')
        self.start, self.op = point, opcode
        self.head.clear()
        self.tail.clear()
        self.need = HEADER_LENGTH[opcode]
        if self.need:
            self.phase = 'header'
        else:
            self._read_tail(emitted)

    def _read_tail(self, emitted):
        self.need = tail_length(self.op, self.head, self.start)
        if self.need:
            self.phase = 'tail'
        else:
            self._emit(emitted)

    def _emit(self, emitted):
        detail = unpack(self.op, self.head, self.tail, self.start)
        if self.op == 'S':
            if detail['count'] != self.count:
                raise WireError(self.start, 'seal differs from number of preceding commands')
            self.phase = 'sealed'
        else:
            self.count += 1
            self.phase = 'opcode'
        emitted.append(Command(self.op, detail, self.start, self.offset))

    def end(self):
        if self.failure:
            raise self.failure
        if self.phase != 'sealed':
            raise WireError(self.offset, f'tape ended in {self.phase} before seal')
        return self.offset

    def position(self):
        return {'phase': self.phase, 'offset': self.offset, 'parsed_commands': self.count,
                'pending_bytes': self.need - len(self.head if self.phase == 'header' else self.tail)
                if self.phase in ('header', 'tail') else 0}


def decode(chunks):
    reader = TapeReader()
    commands = []
    for fragment in chunks:
        commands.extend(reader.feed(fragment))
    reader.end()
    return commands
