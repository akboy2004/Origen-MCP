"""Run bundled Python tests and emit explicit JSON evidence; never download anything."""
import argparse
import importlib.util
import io
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SUITES = {'wheelhouse': 'wheelhouse_test.py', 'windows-job': 'windows_job_test.py'}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('suite', choices=SUITES)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('origen_release_suite', ROOT / 'tests' / SUITES[args.suite])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    counts = {'tests': result.testsRun, 'skipped': len(result.skipped), 'failures': len(result.failures), 'errors': len(result.errors), 'expectedFailures': len(result.expectedFailures), 'unexpectedSuccesses': len(result.unexpectedSuccesses)}
    good = result.wasSuccessful() and counts['tests'] > 0
    status = 'failed' if not good else 'skipped' if counts['skipped'] == counts['tests'] else 'partial' if counts['skipped'] or counts['expectedFailures'] else 'passed'
    print(json.dumps({'status': status, 'suite': args.suite, 'counts': counts, 'failedTests': [str(t) for t, _ in result.failures + result.errors]}))
    return 0 if good else 1

if __name__ == '__main__':
    raise SystemExit(main())
