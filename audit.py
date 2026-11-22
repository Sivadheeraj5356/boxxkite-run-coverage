"""Offline completeness audit for boxxkite first-party runner output.

No commands are executed. Logs are untrusted observations, not attestations.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
import unittest


def audit(task_ids, log):
    if not task_ids or any(not isinstance(t, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', t) for t in task_ids):
        raise ValueError('Expected nonempty kebab-case task IDs')
    if len(set(task_ids)) != len(task_ids):
        raise ValueError('Duplicate task ID in manifest')
    # Only full lines match. Agent output can forge these lines; see README.
    finals = re.findall(r'^([a-z0-9]+(?:-[a-z0-9]+)*): (PASS|FAIL)$', log, re.MULTILINE)
    errors = re.findall(r'^([a-z0-9]+(?:-[a-z0-9]+)*): command failed: .+$', log, re.MULTILINE)
    counts = Counter(t for t, _ in finals)
    observed = set(counts) | set(errors)
    expected = set(task_ids)
    missing = sorted(expected - observed)
    unknown = sorted(observed - expected)
    duplicate = sorted(t for t, n in counts.items() if n > 1)
    passed = sorted(t for t, s in finals if s == 'PASS' and t in expected and counts[t] == 1 and t not in errors)
    failed = sorted({t for t, s in finals if s == 'FAIL' and t in expected} | (set(errors) & expected))
    contradictory = sorted(set(errors) & set(counts))
    complete = not (missing or unknown or duplicate or contradictory)
    return dict(expected=len(expected), passed=passed, failed=failed, missing=missing,
                unknown=unknown, duplicate=duplicate, contradictory=contradictory,
                command_errors=sorted(set(errors) & expected),
                complete=complete, success=complete and len(passed) == len(expected),
                pass_fraction=len(passed) / len(expected))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset', type=Path)
    p.add_argument('log', type=Path)
    p.add_argument('--task', help='audit an intentionally selected single task')
    args = p.parse_args()
    try:
        data = json.loads(args.dataset.read_text())
        ids = [t['id'] for t in data['tasks']]
        if args.task:
            if args.task not in ids:
                raise ValueError('Unknown selected task')
            ids = [args.task]
        result = audit(ids, args.log.read_text())
    except (ValueError, KeyError, TypeError, OSError) as e:
        p.error(str(e))
    print(json.dumps(result, indent=2))
    return 0 if result['success'] else 1


class Tests(unittest.TestCase):
    def test_all_pass(self):
        self.assertTrue(audit(['a', 'b'], 'a: PASS\nb: PASS')['success'])

    def test_early_stop_missing(self):
        r = audit(['a', 'b', 'c'], 'a: FAIL')
        self.assertEqual(r['missing'], ['b', 'c'])
        self.assertEqual(r['pass_fraction'], 0)

    def test_timeout_counts_as_failure(self):
        r = audit(['a'], 'a: command failed: timeout')
        self.assertTrue(r['complete'])
        self.assertEqual(r['failed'], ['a'])
        self.assertFalse(r['success'])

    def test_denominator_includes_missing(self):
        self.assertEqual(audit(['a', 'b'], 'a: PASS')['pass_fraction'], 0.5)

    def test_duplicates_not_success(self):
        r = audit(['a'], 'a: PASS\na: PASS')
        self.assertEqual(r['duplicate'], ['a'])
        self.assertFalse(r['success'])

    def test_unknown_rejected(self):
        self.assertFalse(audit(['a'], 'a: PASS\nx: PASS')['complete'])

    def test_error_and_pass_contradict(self):
        self.assertEqual(audit(['a'], 'a: PASS\na: command failed: timeout')['contradictory'], ['a'])

    def test_noise_ignored(self):
        self.assertTrue(audit(['a'], 'some output\na: PASS\nother output')['success'])

    def test_partial_line_not_final(self):
        self.assertEqual(audit(['a'], 'prefix a: PASS')['missing'], ['a'])

    def test_bad_manifest(self):
        for ids in ([], ['a', 'a'], ['bad id']):
            with self.assertRaises(ValueError):
                audit(ids, '')

    def test_empty_log(self):
        self.assertFalse(audit(['a'], '')['complete'])

    def test_explicit_fail(self):
        self.assertFalse(audit(['a'], 'a: FAIL')['success'])


if __name__ == '__main__':
    raise SystemExit(main())
