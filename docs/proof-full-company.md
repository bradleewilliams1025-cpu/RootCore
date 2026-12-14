# Full company · ten-minute offline proof

**14 December 2026 · Windows · Python 3.12 · RootCore 0.3.0-alpha**

![Clean Full company Team view before enabling schedules](../assets/full-company.png)

The screenshot shows the starting roster in a fresh offline instance. The 24 department leads report to four executives. Each lead has five specialists. The test below used a separate clean instance with the same roster.

## What ran

The CLI built the company with `grow --full`. All 120 worker schedules started off. The harness enabled all 120 through the gateway API, disabled quiet hours for this run and left the shipping light interval at 720 minutes. Each newly enabled worker was due once. RootWorks used the real scheduler, durable SQLite queue, workspace listing, offline planning template, reflection and draft approval path. No external account, real model or paid call was used.

| Check | Observed | Target |
|---|---:|---:|
| Monitoring time | 600.09 seconds | ≥600 seconds |
| Distinct workers completing work | 120 | 120 |
| Completed jobs / expected | 120 / 120 | 120 / 120 |
| Attempts / Growth Rings | 120 / 120 | One each per worker |
| Failed, missing or pending jobs | 0 | 0 |
| Peak simultaneous heavy jobs | 1 | ≤1 |
| Peak process working set | 32.81 MiB | <256 MiB |
| Visible gateway windows | 0 across 2,355 samples | 0 |
| Child launches during scheduled work | 0 | 0 |

The last job finished about six minutes after the first started. The monitor stayed active through ten minutes. The working-set figure includes the Python harness and gateway. It excludes the separate screenshot browser. The test counted overlapping calls to the heavy job handler and sampled visible top-level windows for the gateway process roughly every 250 ms. Sampling can miss brief changes. A Python audit hook counted subprocess launches.

**Scope.** This demonstrates 120 distinct workers taking turns on one machine. It does not measure concurrent model inference, answer quality, live provider reliability or sustained throughput over a day.

## Where the queue fell behind

An additional, overlapping stress run shortened the interval to two minutes. Its five-round target of 600 completions failed. The scheduler skips duplicate work for busy agents. At the delayed final snapshot, 349 jobs were complete and 73 queued. The snapshot waited for the worker lock beyond the ten-minute monitoring window. Those counts are not a ten-minute throughput figure.

Following the run, the worker now yields for 10 ms between jobs to let pending controls acquire the lock. The proof reader now reads SQLite directly at the deadline. The measurements above predate those changes. The stress target remains unverified after the change. Keep schedules light and monitor Jobs before increasing frequency.

## Reproduce

Extract a clean release into a new directory on Windows. Leave loopback port 18995 free. Before starting the gateway or running other tests, run `python -B -S proof.py` there. The harness refuses an existing data directory. It starts a test server in the same process, builds the roster via the CLI and prints a JSON summary after ten minutes. A failed assertion exits with an error. Use a new extraction for each run.
