import hmac
import secrets
from hashlib import sha256

# Keyed into every derived phrase, so it keeps the name the project had when it was
# written. Changing it changes every phrase anybody has derived.
DOMAIN = b"passphrase-cipher/v1"
BLOCK = sha256().digest_size


class RandomStream:
    def read(self, count):
        return secrets.token_bytes(count)


class KeyStream:
    def __init__(self, secret, context):
        if isinstance(secret, str):
            secret = secret.encode("utf-8")
        if not secret:
            raise ValueError("secret must not be empty")
        self._key = hmac.new(secret, DOMAIN, sha256).digest()
        self._context = context.encode("utf-8")
        self._counter = 0
        self._buffer = b""

    def _refill(self):
        message = self._context + b"\x00" + self._counter.to_bytes(8, "big")
        self._buffer += hmac.new(self._key, message, sha256).digest()
        self._counter += 1

    def read(self, count):
        while len(self._buffer) < count:
            self._refill()
        chunk, self._buffer = self._buffer[:count], self._buffer[count:]
        return chunk


# Bumped when the scheme changes what a key means. Version 2 dropped the offset
# day, so every phrase derived under version 1 is unreachable from here -- this is
# a record of the break, not a way back across it.
CONTEXT_VERSION = 2


def context_string(date_key, label, version=CONTEXT_VERSION):
    return f"{version}|{date_key}|{label}"


def uniform_below(stream, bound):
    if bound < 1:
        raise ValueError("bound must be positive")
    if bound == 1:
        return 0
    width = (bound - 1).bit_length()
    span = (width + 7) // 8
    mask = (1 << width) - 1
    while True:
        draw = int.from_bytes(stream.read(span), "big") & mask
        if draw < bound:
            return draw


def choose(stream, options):
    return options[uniform_below(stream, len(options))]
