# SHA-256 Hardware Unit

`rtl/src/sha256_unit.sv` — iterative FIPS 180-4 core.

Byte stream in → 256-bit digest out.  Message schedule + 64 rounds per block,
multi-block and padding supported.

Software mirror: `tests/test_sha256_model.py` ≡ `hashlib` ≡ VM `checksum`.

`OP_SHA256 = 71` is legal in the decoder.
