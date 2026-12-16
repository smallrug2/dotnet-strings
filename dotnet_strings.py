"""Extract printable ASCII strings from any binary file.

Generalizes two Windows-only .NET DLL scanners (hardcoded Steam paths)
into a portable `strings`-like tool that runs on Windows and Linux
against any file.

Usage examples:
    python dotnet_strings.py --file app.dll
    python dotnet_strings.py --file game.dll --keywords Upgrade,Level,Module --minlen 5
    python dotnet_strings.py --file lib.so --all --limit 50

Platform notes:
    Windows + Linux. Reads the file in buffered chunks so large
    binaries do not need to fit in memory at once.

Dependencies:
    Standard library only (argparse, sys, os).
"""

import argparse
import os
import sys

__version__ = "1.1.0"

DEFAULT_KEYWORDS = ["Upgrade", "Level", "Module", "Assembly", "Version"]
CHUNK_SIZE = 1024 * 1024  # 1 MiB per read


def iter_strings(path, minlen):
    """Yield printable ASCII strings (len >= minlen) from a binary file."""
    carry = bytearray()  # tail of previous chunk that may continue
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                if len(carry) >= minlen:
                    yield carry.decode("ascii")
                return
            data = bytes(carry) + chunk
            start = None
            for i, b in enumerate(data):
                if 32 <= b <= 126:  # printable ASCII range
                    if start is None:
                        start = i
                else:
                    if start is not None:
                        token = data[start:i]
                        # If token touches the chunk end it may continue.
                        if i == len(data) and chunk:
                            carry = bytearray(token)
                        elif len(token) >= minlen:
                            yield token.decode("ascii")
                        start = None
            else:
                # Handle a run reaching the very end of `data`.
                if start is not None:
                    if chunk:
                        carry = bytearray(data[start:])
                    elif len(data) - start >= minlen:
                        yield data[start:].decode("ascii")
                else:
                    carry = bytearray()


def build_parser():
    p = argparse.ArgumentParser(description="Extract printable ASCII strings from a binary.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--file", required=True,
                   help="Path to the binary file to scan.")
    p.add_argument("--minlen", type=int, default=4,
                   help="Minimum string length (default: %(default)s).")
    p.add_argument("--keywords", default=",".join(DEFAULT_KEYWORDS),
                   help="Comma-separated substrings to filter on "
                        "(case-insensitive). Empty string disables filtering.")
    p.add_argument("--all", action="store_true",
                   help="Print all strings (ignore --keywords filter).")
    p.add_argument("--limit", type=int, default=200,
                   help="Max strings to print; 0 = no limit (default: %(default)s).")
    p.add_argument("--output", default=None,
                   help="Write matching strings to this UTF-8 file.")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)

    if not os.path.isfile(args.file):
        print("error: file not found: %s" % args.file, file=sys.stderr)
        return 2
    if args.minlen < 1:
        print("error: --minlen must be >= 1", file=sys.stderr)
        return 2

    keywords = []
    if not args.all and args.keywords.strip():
        keywords = [k.lower() for k in args.keywords.split(",") if k.strip()]

    matched = []
    total = 0
    for s in iter_strings(args.file, args.minlen):
        total += 1
        if keywords and not any(k in s.lower() for k in keywords):
            continue
        matched.append(s)
        if args.limit and len(matched) >= args.limit:
            break

    print("scanned: %s  (strings seen: %d, shown: %d)"
          % (args.file, total, len(matched)))
    if keywords:
        print("filter: %s" % ", ".join(keywords))
    for s in matched:
        print("  %s" % s)
    if args.limit and len(matched) >= args.limit:
        print("(output capped at --limit %d; use --limit 0 for all)" % args.limit)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write("\n".join(matched))
        print("saved to: %s" % args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
