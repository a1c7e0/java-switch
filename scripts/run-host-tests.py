#!/usr/bin/env python3
"""Parallel per-module unittest runner with --fast and --full modes."""
import argparse
import concurrent.futures
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
HEAVY_TESTS = {
    'test_openjdk25_fatal_heap_report_patch',
    'test_openjdk25_ffm_host',
    'test_openjdk25_prepare',
}


def run_module(module_name, verbose):
    start = time.monotonic()
    env = os.environ.copy()
    pythonpath = [str(ROOT / 'tests'), str(ROOT / 'scripts')]
    if env.get('PYTHONPATH'):
        pythonpath.append(env['PYTHONPATH'])
    env['PYTHONPATH'] = os.pathsep.join(pythonpath)
    cmd = [sys.executable, '-m', 'unittest']
    if verbose:
        cmd.append('-v')
    cmd.append(module_name)
    proc = subprocess.run(cmd, cwd=ROOT, env=env, text=True, capture_output=True)
    elapsed = time.monotonic() - start
    return module_name, proc.returncode, elapsed, proc.stdout + proc.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fast', action='store_true', help='skip heavy tar/JDK extraction tests')
    mode.add_argument('--full', action='store_true', help='run all host test modules (default)')
    parser.add_argument('-j', '--jobs', type=int, default=max(1, os.cpu_count() or 1))
    parser.add_argument('-q', '--quiet', action='store_true')
    args = parser.parse_args()

    modules = sorted(p.stem for p in (ROOT / 'tests').glob('test_*.py'))
    if args.fast:
        modules = [m for m in modules if m not in HEAVY_TESTS]
    if not modules:
        raise SystemExit('No test modules discovered')

    t0 = time.monotonic()
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_module, mod, not args.quiet): mod for mod in modules}
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())

    results.sort(key=lambda item: item[2], reverse=True)
    failures = [item for item in results if item[1] != 0]
    for mod, rc, elapsed, output in sorted(results, key=lambda item: item[0]):
        status = 'PASS' if rc == 0 else f'FAIL({rc})'
        print(f'[{status}] {mod} ({elapsed:.2f}s)')
        if rc != 0:
            print(output)
    total = time.monotonic() - t0
    print(f'Ran {len(results)} test modules in {total:.2f}s using {args.jobs} workers '
          f'({len(results) - len(failures)} passed, {len(failures)} failed).')
    if failures:
        sys.exit(1)


if __name__ == '__main__':
    main()
