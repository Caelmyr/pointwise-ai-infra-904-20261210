import fcntl
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path


class Refusal(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', value):
        raise Refusal('name', 'use a lowercase equipment or archive name')
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Refusal('range', f'expected an integer from {low} through {high}')
    return value


def label(value, limit=64):
    if not isinstance(value, str) or not value or len(value) > limit or not value.isprintable() or not value.strip():
        raise Refusal('label', 'expected a printable label')
    return value


def fields(value, *expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise Refusal('fields', 'expected keys ' + ', '.join(expected))
    return value


def array(value, low, high):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise Refusal('array', f'expected {low}..{high} entries')
    return value


def raw_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Shelf:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def lock(self):
        with open(self.root / '.desk-lock', 'ab') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def read(self, area, name, optional=False):
        path = self.root / area / (slug(name) + '.json')
        try:
            return json.loads(path.read_bytes())
        except FileNotFoundError:
            if optional:
                return None
            raise Refusal('missing', f'{name} was not filed in {area}') from None

    def names(self, area):
        return sorted(path.stem for path in (self.root / area).glob('*.json'))

    def immutable(self, area, name, value):
        prior = self.read(area, name, optional=True)
        if prior is not None:
            if prior != value:
                raise Refusal('conflict', f'{name} already has different contents')
            return prior
        self.put(area, name, value)
        return value

    def put(self, area, name, value):
        self.write_bytes(self.root / area / (slug(name) + '.json'), raw_json(value) + b'\n')

    def write_bytes(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix='.write-', dir=path.parent)
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)
