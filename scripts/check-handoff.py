#!/usr/bin/env python3
"""Verify HANDOFF.md stays in sync with repository changes.

Two checks, both fatal:

1. Structure — HANDOFF.md exists at the repository root, carries a
   ``<!-- HANDOFF-UPDATED: <ISO-8601 with offset> -->`` marker, and its
   custom-instruction block (the ```text fence) is at most 1500 characters.
   The user's instruction budget for downstream agents is 1500 characters; the
   block is the paste-ready form of it, so it must stay inside that budget.

2. Sync — when a push touches configuration, patches or build scripts, the same
   push must touch HANDOFF.md. The guarded paths are the ones whose change
   invalidates what the document asserts (board.toml, feeds.toml, configs/,
   patches/, scripts/, drivers/, dts/, soc/, package-gpu/, vendor/gpu/). A doc
   that drifts from the tree is worse than no doc, so this fails the build.

Usage:
    scripts/check-handoff.py                      # structure only
    scripts/check-handoff.py --base A --head B    # structure + sync against a git range
    CHANGED_FILES="a b c" scripts/check-handoff.py
"""
import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'HANDOFF.md'
MARKER = re.compile(r'<!--\s*HANDOFF-UPDATED:\s*(\S+)\s*-->')
INSTRUCTION_FENCE = re.compile(r'```text\n(.*?)\n```', re.S)
INSTRUCTION_BUDGET = 1500

# Paths whose change must be accompanied by a HANDOFF.md edit in the same push.
GUARDED = ('board.toml', 'feeds.toml', 'configs/', 'patches/', 'scripts/', 'drivers/',
           'dts/', 'soc/', 'package-gpu/', 'vendor/gpu/', 'userland/')


def fail(message):
    print(f'::error file=HANDOFF.md::{message}')
    sys.exit(1)


def check_structure():
    if not DOC.is_file():
        fail('HANDOFF.md is missing from the repository root')
    text = DOC.read_text(encoding='utf-8')

    match = MARKER.search(text)
    if not match:
        fail('missing the <!-- HANDOFF-UPDATED: <timestamp> --> marker')
    stamp = match.group(1)
    try:
        parsed = datetime.fromisoformat(stamp)
    except ValueError:
        fail(f'HANDOFF-UPDATED is not an ISO-8601 timestamp: {stamp!r}')
    if parsed.tzinfo is None:
        fail(f'HANDOFF-UPDATED needs a UTC offset, as `date +%Y-%m-%dT%H:%M:%S%z` prints: {stamp!r}')

    block = INSTRUCTION_FENCE.search(text)
    if not block:
        fail('missing the ```text custom-instruction block')
    length = len(block.group(1))
    if length > INSTRUCTION_BUDGET:
        fail(f'the custom-instruction block is {length} characters, over the {INSTRUCTION_BUDGET} budget')
    print(f'HANDOFF.md: marker {stamp}, instruction block {length}/{INSTRUCTION_BUDGET} characters')
    return text


def changed_files(args):
    if args.base and args.head:
        out = subprocess.check_output(['git', 'diff', '--name-only', args.base, args.head],
                                      cwd=ROOT, text=True)
        return [line for line in out.splitlines() if line.strip()]
    if os.environ.get('CHANGED_FILES'):
        return os.environ['CHANGED_FILES'].split()
    return []


def check_sync(files, text):
    touched = [path for path in files if path.startswith(GUARDED)]
    if not touched:
        print('HANDOFF sync: no guarded path changed, nothing to verify')
        return
    if 'HANDOFF.md' not in files:
        fail('guarded paths changed without a HANDOFF.md update in the same commit: '
             + ', '.join(sorted(touched)[:8]))
    print(f'HANDOFF sync: {len(touched)} guarded path(s) changed and HANDOFF.md was updated')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--base', help='base git revision of the push')
    parser.add_argument('--head', help='head git revision of the push')
    args = parser.parse_args(argv)
    text = check_structure()
    check_sync(changed_files(args), text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
