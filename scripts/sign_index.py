#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Sign the published index.json with moybyte-org/carts' review key.

A console trusts a Python cart only from a reviewed index: one whose
signature verifies against the review key's public half, which every
Moybyte image carries (runtime/carts/cart_index.py's REVIEW_KEYS). The
signature covers the scheme line and the document's bytes as they are and
rides in the document as its last member, in place of the closing brace,
so nothing re-serializes the index on either side. This is moybyte's
tools/ota_sign.py sign-index; change one, change both.

    python3 scripts/sign_index.py _site/index.json   # key in $MOYBYTE_REVIEW_KEY
"""
import os
import sys

INDEX_SCHEME = b"moybyte-index-v1\n"
INDEX_TAIL = b', "sig": "'


def unsigned(data):
    data = data.rstrip()
    at = data.rfind(INDEX_TAIL)
    if at >= 0 and data.endswith(b'"}'):
        return data[:at] + b"}"
    return data


def sign(data, key_pem):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    body = unsigned(data)
    if not body.endswith(b"}"):
        raise SystemExit("index.json is not a JSON object")
    key = serialization.load_pem_private_key(key_pem, password=None)
    sig = key.sign(INDEX_SCHEME + body, padding.PKCS1v15(), hashes.SHA256()).hex()
    return body[:-1] + INDEX_TAIL + sig.encode() + b'"}\n'


def main(path):
    key = os.environ.get("MOYBYTE_REVIEW_KEY", "").encode()
    if not key.strip():
        raise SystemExit("MOYBYTE_REVIEW_KEY is not set")
    with open(path, "rb") as f:
        data = f.read()
    with open(path, "wb") as f:
        f.write(sign(data, key))
    print("signed", path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site/index.json")
