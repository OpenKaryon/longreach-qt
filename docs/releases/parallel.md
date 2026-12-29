# Parallel release builds

Preview the complete matrix offline from the repository root.

```sh
python -B scripts/build/build-all.py --plan
```

The preview uses the same dependency and resource selector as execution.
Each row is a possible batch assuming all jobs finish together. During a run
the next eligible job can start as soon as a slot and its resources are free.
The preview does not contact Docker, run Make, inspect guests or create logs.
The ordinary `--list` and default builder retain their 33-profile scope.

## Limits

| Option | Release default | Meaning |
| --- | ---: | --- |
| `--jobs` | 3 | Concurrent recipes, including prerequisites |
| `--cpu-budget` | 18 | Sum of requested compiler jobs |
| `--memory-gb` | 28 | Sum of job memory reservations, GiB |
| `--make-jobs`, `--desktop-memory-gb` | 5, 9 | Desktop jobs and GiB per recipe |
| `--android-make-jobs`, `--android-memory-gb` | 4, 8 | Android jobs and GiB per recipe |
| `--ios-jobs`, `--ios-memory-gb` | 4, 10 | iOS jobs and GiB per recipe |
| `--min-free-gb` | 12 | Minimum available host memory before admitting a recipe |
| `--start-gap` | 30 | Seconds between starts while the last job is active |
| `--sample-seconds` | 10 | Poll interval in seconds |
| `--memory-timeout` | 600 | Maximum seconds waiting for memory with no running job |

Execution checks the Docker CPU count and leaves at least 2 GiB outside
the configured budget for Docker. Use a Docker builder with BuildKit
`--resource` support. CPU quota and memory limits apply per build step.
Desktop, Android and iOS app containers also get CPU and memory limits. BuildKit
can run multiple steps per recipe. Engine overhead, host packaging and
other applications can raise total usage above the scheduled reservation.

`memory.jsonl` in the run log directory records timestamp, active targets,
available host GiB, the pause flag, scheduled CPU and memory reservations,
and Docker capacity. Only host availability is a live memory reading.
Low or unavailable readings pause new recipes including the first one.
Running recipes continue through their steps. An idle timeout fails the run.
Use `progress.log` and `summary.json` for retries, skips and final results.

## Inputs and launch

Prepare the [fresh run](next.md), including the private Apple downloads,
the pinned desktop inputs, PowerShell 7, Android SDK and
[API4 inputs](../targets/qt4-android-donut.md). Keep the Android emulator
stopped. Use the standard SDK and output locations without environment
overrides. Keep the following JSON outside the checkout. Paths are relative
to that file or absolute. Replace each placeholder with a SHA-256 digest
from the corresponding original archive. The Snow host manifest supplies
its own `archive_sha256`.

```json
{
  "host_archive": "snow-host-inputs.tar.bz2",
  "host_manifest": "snow-host-inputs.json",
  "simulator-3.2":  {"path": "sim32.tar.xz", "sha256": "<digest>"},
  "simulator-4.0":  {"path": "sim40.tar.xz", "sha256": "<digest>"},
  "simulator-4.3":  {"path": "sim43.tar.xz", "sha256": "<digest>"},
  "simulator-5.0":  {"path": "sim50.tar.xz", "sha256": "<digest>"},
  "simulator-17.2": {"path": "sim172.tar.xz", "sha256": "<digest>"},
  "device-3.2":     {"path": "arm32.tar.xz", "sha256": "<digest>"},
  "device-4.0":     {"path": "arm40.tar.xz", "sha256": "<digest>"},
  "device-5.0":     {"path": "arm50.tar.xz", "sha256": "<digest>"}
}
```

Validate these files offline first. The iOS coordinators repeat their own
checks before consuming them. The real run requires Windows, a clean
checkout, empty output roots and an already empty context-backed engine.
The wrapper performs no cleanup. In PowerShell, set `$Context` and
`$InputsFile` to the chosen context and JSON path before use.

```powershell
python -B scripts/build/build-all.py --plan --ios-inputs $InputsFile
```

Only when ready to compile, run the following command and confirm the prompt.

```powershell
python -B scripts/build/fresh_run.py --context $Context -- python -B scripts/build/build-all.py --release --ios-inputs $InputsFile
```

The scheduler includes LLVM, Qt 6 host and two iOS toolchains as four
prerequisites. Qt 6 Android uses the completed Linux x64 SDK. The two
writers of the Qt 6 cross-host tag run separately. Android recipes share
bootstrap tools and iOS recipes share a container guard. Each family
therefore gets one active mobile recipe and both can overlap with desktop
builds. Failed prerequisites block only their dependents. By default one
serial retry pass follows. Per-profile iOS exports go under
`artifacts/ios/<profile>`. The build summary covers compilation and
packaging. The four audit-only desktop ARM64 profiles also check all nine
exported programs against their manifest, architecture and import baseline.
Windows PE loader requirements must fit Windows 10 (production LLD emits
6.0), and Mach-O files must target macOS 11.0. These checks do not prove
that every imported symbol exists on the minimum OS. Save the audit output
alongside the candidate. Runtime, audit coverage, and device qualification still require
separate evidence in the [release matrix](next.md).
