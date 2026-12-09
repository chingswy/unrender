"""Run a command under an advisory GPU lock shared by cooperating processes."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import time


def main():
    default = Path(__file__).resolve().parents[1] / 'build' / 'gpu.lock'
    parser = argparse.ArgumentParser(description=__doc__, usage='%(prog)s [--lock PATH] -- COMMAND [ARG ...]')
    parser.add_argument('--lock', type=Path, default=os.environ.get('UNRENDER_GPU_LOCK', default),
                        help='Shared lock file (default: UNRENDER_GPU_LOCK or build/gpu.lock in this repository)')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('Supply a command after --')
    path = args.lock.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as lock:
        start = time.monotonic()
        fcntl.flock(lock, fcntl.LOCK_EX)
        print(f'[gpu] acquired {path} after {time.monotonic()-start:.1f}s', flush=True)
        # Inherit the lock so terminating the wrapper alone cannot release a live GPU job.
        result = subprocess.run(command, pass_fds=(lock.fileno(),))
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
