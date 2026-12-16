#!/usr/bin/env python3
"""Draw the status-bar symbols once, with Neuronte, into a plain image file.

    art/symbols/draw.py NEURONTE_DIR OUT.ksym

Only this script needs Neuronte (https://github.com/itsmygithubacct/neuronte-v2).
kilix-os installs the finished drawings, not the library or its weights.

The file: "KSYM1\n", a JSON line {"width", "height", "symbols": [code points]},
then zlib data holding one 8-bit coverage mask per symbol, rows from the top.
Each mask is a box two cells wide and one cell high.
"""
import ctypes
import json
import sys
import zlib
from pathlib import Path

SIZE = 192
SYMBOLS = (
    0xeab9, 0xf028, 0xf073, 0xf0e7, 0xf1eb, 0xf2c9,
    *range(0xf0079, 0xf0084), 0xf0091, 0xf0156, 0xf0219, 0xf0293, 0xf030c,
    0xf035b, 0xf036c, 0xf036d, 0xf05cb, 0xf072e, 0xf0731, 0xf0734, 0xf0737,
    0xf08ae,
)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    lib = ctypes.CDLL(str(root / "build/libneuronte.so"))
    lib.neuronte_open_file.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.neuronte_untrained.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    lib.neuronte_coverage.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_float)]
    net = ctypes.c_void_p()
    weights = root / "weights/neuronte-kilix-chrome-v2.nrt"
    if lib.neuronte_open_file(bytes(weights), ctypes.byref(net)):
        sys.exit(f"cannot open {weights}")
    masks = []
    for symbol in SYMBOLS:
        if lib.neuronte_untrained(net, symbol):
            sys.exit(f"U+{symbol:04X} is not in {weights.name}")
        # The net's two-cell box is asked for at twice its height, and each
        # pair of rows is averaged.
        count = SIZE * SIZE * 2
        tall = (ctypes.c_float * count)()
        if lib.neuronte_coverage(net, symbol, SIZE, SIZE * 2, 0, tall):
            sys.exit(f"U+{symbol:04X} could not be drawn")
        for y in range(SIZE):
            row = 2 * y * SIZE
            masks.append(bytes(
                min(255, max(0, round((tall[row + x] + tall[row + SIZE + x]) * 127.5)))
                for x in range(SIZE)))
    head = json.dumps({"width": SIZE, "height": SIZE, "symbols": SYMBOLS}).encode()
    out.write_bytes(b"KSYM1\n" + head + b"\n" + zlib.compress(b"".join(masks), 9))


if __name__ == "__main__":
    main()
