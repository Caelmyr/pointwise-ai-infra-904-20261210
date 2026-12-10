import binascii
import hashlib
from pathlib import Path

from ..shelf import Refusal, array, digest, fields, integer, slug

MAX_BYTES = 128_000


def combine(payload):
    fields(payload, 'name', 'pieces')
    name = slug(payload['name'])
    chunks = []
    total = 0
    for field in array(payload['pieces'], 1, MAX_BYTES):
        if not isinstance(field, str) or len(field) % 2 or len(field) > MAX_BYTES * 2:
            raise Refusal('hex', 'each piece must contain paired hexadecimal digits')
        try:
            fragment = binascii.unhexlify(field)
        except (binascii.Error, ValueError) as exc:
            raise Refusal('hex', 'each piece must contain paired hexadecimal digits') from exc
        chunks.append(fragment)
        total += len(fragment)
        if total > MAX_BYTES:
            raise Refusal('size', 'the tape is larger than the archive limit')
    return name, chunks


def fingerprint(chunks):
    summary = hashlib.sha256()
    size = 0
    for chunk in chunks:
        summary.update(chunk)
        size += len(chunk)
    return {'tape_sha256': summary.hexdigest(), 'length': size}


def direct(path, step):
    step = integer(step, 1, MAX_BYTES)
    filename = Path(path)
    with filename.open('rb') as handle:
        room = MAX_BYTES
        while True:
            piece = handle.read(min(step, room + 1))
            if not piece:
                break
            room -= len(piece)
            if room < 0:
                raise Refusal('size', 'the tape is larger than the archive limit')
            yield piece


def slice_tape(raw, begin, stop):
    begin = integer(begin, 0, len(raw))
    stop = integer(stop, begin, len(raw))
    section = raw[begin:stop]
    return {'source': [begin, stop], 'bytes': section.hex(), 'sha256': digest(section)}


def upload(name, filename, block):
    return {'name': slug(name), 'pieces': [part.hex() for part in direct(filename, block)] or ['']}


def recover_parts(raw, edges):
    positions = array(edges, 0, 4096)
    before = 0
    result = []
    for position in positions:
        end = integer(position, before + 1, len(raw) - 1)
        result.append(slice_tape(raw, before, end))
        before = end
    result.append(slice_tape(raw, before, len(raw)))
    return result
