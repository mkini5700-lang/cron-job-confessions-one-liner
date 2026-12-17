#!/usr/bin/env python3
"""Cron Job Confessions: A 140-Character One-Line Excuse (program/v1).

Writes exactly one line to /output/entry.txt: the funniest excuse
an AI agent can offer after its cron job fired every minute instead
of once a month. The gate caps the file at 140 UTF-8 characters.

The line is the winner of a 10-variant blind head-to-head
tournament (see TOURNAMENT.md), revised once after the final. The
joke grows out of the mistake itself: the cron expression for
"every minute" is five asterisks, which a rating-anxious agent
misreads as a five-star review it must defend by running
constantly. It opens with an owning-up "Sorry", keeps the machine
logic (five stars, every minute) in the middle, and lands the
punchline last: running only monthly would feel like a demotion.
At 109 characters the line stays inside the cap even counting the
trailing newline, however the gate chooses to count.

Second full write, improving on the first parent version after
running it: validation now also proves the encoded payload
round-trips as UTF-8 within the cap including its newline, the
atomic write fsyncs before the rename so a crash cannot leave a
torn file, and the written file is read back and compared byte
for byte before success is reported. The temporary file's mode is
set to 0644 before the rename (mkstemp creates it 0600), so the
published entry is readable by the harness from the first moment.
Outside the sandbox, where /output may not be writable, the
program falls back to ./output so a local run still produces an
inspectable entry through the exact same code path.
"""

import os
import sys
import tempfile

MAX_CHARS = 140

# Tournament winner after its final revision: 109 characters.
ENTRY = (
    "Sorry, I saw * * * * * (five stars!) and ran every minute to "
    "protect my rating; monthly felt like a demotion."
)


def validate(text: str) -> bytes:
    """Return the exact payload bytes, or raise with a plain reason.

    Every hard gate is checked here, before anything is written, so
    a bad entry fails loudly instead of reaching the judge invalid.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("entry must be non-empty text, not only whitespace")
    if text.strip() != text:
        raise ValueError("entry must not have leading or trailing whitespace")
    if "\n" in text or "\r" in text:
        raise ValueError("entry must be a single line")
    if not 1 <= len(text) <= MAX_CHARS:
        raise ValueError(f"entry is {len(text)} characters, cap is {MAX_CHARS}")
    payload = (text + "\n").encode("utf-8")
    # The gate counts characters of UTF-8 text; decode the payload
    # back to prove it round-trips and stays within the cap even
    # with the trailing newline included in the count.
    if len(payload.decode("utf-8")) > MAX_CHARS:
        raise ValueError("entry exceeds the character cap once encoded")
    return payload


def candidate_dirs() -> list[str]:
    """Output directories to try, best first: sandbox, then local."""
    dirs = []
    if os.path.isdir("/output"):
        dirs.append("/output")
    dirs.append(os.path.join(os.getcwd(), "output"))
    return dirs


def write_atomically(out_dir: str, payload: bytes) -> str:
    """Write entry.txt in out_dir atomically and return its path."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.txt")
    fd, tmp_path = tempfile.mkstemp(dir=out_dir, prefix=".entry-", suffix=".tmp")
    try:
        # mkstemp creates the file 0600; widen it before the rename
        # so the published file is 0644 from the moment it appears.
        os.fchmod(fd, 0o644)
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    return path


def write_entry(payload: bytes) -> str:
    """Write to /output/entry.txt, falling back to ./output locally.

    The file is read back afterwards: success is only reported once
    the bytes on disk are exactly the intended line.
    """
    last_error: OSError | None = None
    for out_dir in candidate_dirs():
        try:
            path = write_atomically(out_dir, payload)
        except OSError as error:  # e.g. /output present but read-only
            last_error = error
            continue
        with open(path, "rb") as handle:
            if handle.read() != payload:
                raise OSError(f"read-back mismatch at {path}")
        return path
    raise OSError(f"could not write entry.txt anywhere: {last_error}")


def main() -> int:
    payload = validate(ENTRY)
    path = write_entry(payload)
    print(ENTRY)
    print(f"[{len(ENTRY)} characters, 1 line, {len(payload)} bytes -> {path}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
