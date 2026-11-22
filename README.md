# boxxkite Run Coverage Audit

Independent application demo for the Founding AI/Agent Infrastructure Engineer role. A small offline check that asks: did every selected task actually produce an outcome?

## Why

The current first-party runner evaluates tasks through `all(_run_task(...) for task in selected)`. Python short-circuits after the first false result. A log can therefore contain only the first failure, with later selected tasks never attempted. Its command-error path returns before printing a final PASS/FAIL line.

Sources inspected 22 November 2026:
- https://github.com/EvAlssment/boxxkite/blob/main/benchmarks/runner.py
- https://github.com/EvAlssment/boxxkite/tree/main/benchmarks

This does not mean the upstream runner falsely reports success. It returns failure. This tool makes missing coverage explicit for downstream analysis and keeps the selected manifest as the denominator.

## Run

Python 3.9+, standard library only. It reads files, never launches an agent, opens a session or executes a command.

```sh
python -m unittest audit -v
python audit.py /path/to/boxxkite/benchmarks/boxxkite-bench-v1/tasks.json run.log
# For a deliberately single-task run:
python audit.py tasks.json run.log --task py-stats-001
```

Supply a log captured from stdout and stderr. Output JSON separates passed, failed, missing, duplicate, unknown and contradictory results. Exit 0 means every expected task has one unambiguous passing final line. Exit 1 covers failures or incomplete evidence; invalid input exits 2.

12 unit tests cover early-stop omissions, command errors, fixed denominators, duplicate outcomes, unknown tasks, contradictory evidence, noisy logs and manifest validation. Tested with the current three-task upstream manifest, using synthetic result lines. No hosted session, model run or production workload was used.

## Limits

This checks reporting completeness, not semantic task quality, model capability or isolation. It reads IDs from the manifest, not the full upstream schema. It does not distinguish timeout from other command errors. Child-process output can forge PASS/FAIL lines; logs are not a trusted attestation. A real integration should emit structured results on a separate channel, preserve runner exit codes and record one outcome per selected task without short-circuiting. Pin upstream revisions before relying on the parser, since output can change.

No affiliation with boxxkite and no security or performance claims.
