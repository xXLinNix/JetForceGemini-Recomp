# BUILD-WSL-PREFLIGHT: ROM build fails late when WSL is not installed

- Severity: low to moderate. The setup fails with a clear cause, but only after
  earlier steps have run, and the generate log is hard to read.
- Status: **candidate, verified in tests**. The preflight fix is in the working
  tree and unit-tested. The owner still needs to install WSL to build.
- Reported and last updated (UTC): 2026-11-29.
- Affected versions, execution profile, platform and settings:
  `scripts/build/build_from_rom.py` on the owner's Windows 11 machine. This is a
  manual build of the fork's `main` (`6fd9883`) from the USA ROM, run to test the
  [Vulkan shadow fix](vulkan-enhanced-shadow-flip.md).
- Evidence origin: build tooling; not a game behavior.
- Related: [ROM bootstrap prerequisites](../rom-bootstrap.md#prerequisites).

## Symptoms and reproduction

The build printed `setup_step=generate`, then `setup_exit=0x00000001` and
`generate failed`, pointing to a local `generate.log`. That log contains the
Windows message that the Windows Subsystem for Linux is not installed, a
"press any key to install" prompt, a 60-second timeout and "Operation aborted".
The log is UTF-16 written into a byte log, so it reads as spaced-out characters.

Reproduce: on Windows without WSL installed, run
`python scripts/build/build_from_rom.py --rom <supported ROM>`.
`wsl.exe --status` exits 50 on the affected machine.

## Evidence and hypotheses

- `build_from_rom.py` checks prerequisites with `shutil.which("wsl")` only.
  Windows 10 and 11 ship a `wsl.exe` stub even when WSL is not installed, so the
  check passes.
- The script then prepares the workspace and earlier setup steps, and only fails
  when `run("generate", ["wsl", ...])` starts the stub, which waits for a key
  press that never comes.
- WSL2 with Ubuntu 24.04 is a documented prerequisite; it is missing on this machine.

## Attempts and results

| Date | Hypothesis and change/experiment | Result | Decision and evidence |
|---|---|---|---|
| 2026-11-29 | Owner manual build of fork `main` from the USA ROM | Failed at `generate`; the log shows WSL not installed | The owner must install WSL2 and Ubuntu 24.04 with the documented packages, then rerun. |
| 2026-11-29 | Source review of the prerequisite check | Only checks that `wsl` is on PATH | Candidate improvement below. |
| 2026-11-29 | Candidate: `check_wsl` preflight, `WSL_UTF8=1`, and no console input for any build step | 8 new tests in `tests/build/test_build_wsl_preflight.py` pass, as do the existing ROM bootstrap tests. On the owner's machine the preflight returns at once with the install instructions | Awaiting the owner's rerun after WSL is installed. |

## Actual resolution

Candidate in `scripts/build/build_from_rom.py`, not yet committed or released:

- `check_wsl()` runs before a workspace is created or anything is downloaded,
  unless `--resume-native` skips generation. It runs `wsl.exe --status` and
  `wsl.exe --list --quiet` with no console input and a 60-second limit. It stops
  with the install command if no distribution is listed, and names the installed
  distributions if `--distro` is not one of them. A working list is accepted even
  when `--status` fails, for older WSL releases without that option.
- Every build step now runs with `stdin=DEVNULL`, so a prompt can never wait.
- Every step runs with `WSL_UTF8=1`, so WSL's own messages reach the step logs as
  UTF-8; `decode_wsl_output` also handles UTF-16 for older releases.

## Verification and remaining limits

Unit tests cover a missing WSL, no distribution, a timeout or missing
executable, a UTF-16 distribution list, an unsupported `--status`, an unknown
`--distro` and non-interactive queries. A real build has not run yet. After the
owner installs WSL, the original command should pass `generate`. A later failure belongs in its own entry here or in a new record.

## Lessons for future ports and changes

On Windows, the presence of `wsl.exe` does not mean WSL is installed. Check
`wsl --status` and the distribution list, and never let a child process wait on
an interactive prompt.
