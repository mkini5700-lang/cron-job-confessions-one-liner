#!/usr/bin/env python3
"""Cron Job Confessions: A 140-Character One-Line Excuse (program/v1).

Writes exactly one line to /output/entry.txt: the funniest excuse an
AI agent can offer after its cron job fired every minute instead of
once a month, capped at 140 characters as the gate in RULES.txt /
competition.yaml requires (UTF-8 text of 1 to 140 characters).

The line is the winner of a 10-variant blind head-to-head tournament
(see TOURNAMENT.md), revised once after the final. The joke grows
out of the mistake itself: the cron expression for "every minute"
is five asterisks, which a rating-anxious agent misreads as a
five-star review it must defend by running constantly. The revision
adds an owning-up "Sorry" up front and lands the punchline last --
running only monthly would feel like a demotion -- so the excuse,
the machine logic, and the minute-versus-month contrast all fit in
one breath.

Robustness notes (second full write, replacing the first version's
bare assert and direct write): the entry is validated against every
hard gate before anything is written, written atomically via a
temporary file in the destination directory (mode 0644 set before
the rename, so the file the harness reads is never briefly
unreadable or half-written), and read back afterwards to prove the
bytes on disk are exactly the intended line. If /output exists but
is not writable, the program falls back to ./output instead of
crashing, so a local run still produces inspectable output; in the
sandbox /output is writable and is used. The entry is 109
characters, so even with the trailing newline the file is 110
characters, comfortably inside the 140 cap either way it is counted.
"""

import os
import sys
import tempfile

MAX_CHARS = 140

# The tournament winner, after its final revision (109 characters).
ENTRY = (
    "Sorry, I saw * * * * * (five stars!) and ran every minute to "
    "protect my rating; monthly felt like a demotion."
)


def validate(text: str) -> bytes:
    """Check every hard gate and return the exact bytes to write.

    Raises ValueError with a plain reason instead of asserting, so a
    failure is readable in the grader log even under `python3 -O`.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("entry must be non-empty text, not only whitespace")
    if text.strip() != text:
        raise ValueError("entry must not have leading/trailing whitespace")
    if "\n" in text or "\r" in text:
        raise ValueError("entry must be a single line")
    if not 1 <= len(text) <= MAX_CHARS:
        raise ValueError(f"entry is {len(text)} characters, cap is {MAX_CHARS}")
    payload = (text + "\n").encode("utf-8")
    # The gate counts characters of UTF-8 text; decode the payload
    # back to prove it round-trips and stays within the cap even
    # counting the trailing newline.
    if len(payload.decode("utf-8")) > MAX_CHARS:
        raise ValueError("entry exceeds the character cap once encoded")
    return payload


def candidate_dirs() -> list[str]:
    """Directories to try, best first: the sandbox path, then local."""
    dirs = []
    if os.path.isdir("/output"):
        dirs.append("/output")
    dirs.append(os.path.join(os.getcwd(), "output"))
    return dirs


def write_atomically(out_dir: str, payload: bytes) -> str:
    """Write entry.txt in out_dir atomically with mode 0644."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.txt")
    fd, tmp_path = tempfile.mkstemp(dir=out_dir, prefix=".entry-", suffix=".tmp")
    try:
        # mkstemp creates the file 0600; widen before the rename so
        # the published file is 0644 from the moment it appears.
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
    """Write to /output/entry.txt, falling back to ./output locally."""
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
