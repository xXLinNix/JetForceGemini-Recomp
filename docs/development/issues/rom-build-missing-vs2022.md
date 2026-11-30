# BUILD-VS2022-PREFLIGHT: ROM build fails at configure without Visual Studio 2022

- Severity: low to moderate. The cause is clear, but it is reported only after
  the long ROM generation step has finished.
- Status: **candidate, verified in tests** for the early check. The owner still
  needs the Visual Studio 2022 C++ toolset to build.
- Reported and last updated (UTC): 2026-11-29.
- Affected versions, execution profile, platform and settings:
  `scripts/build/build_from_rom.py` on the owner's Windows 11 machine. This is a
  manual build of fork `main` (`f43ee63`) from the USA ROM. It ran after
  [BUILD-WSL-PREFLIGHT](rom-build-missing-wsl.md) was resolved by installing WSL.
- Evidence origin: build tooling; not a game behavior.
- Related: [ROM bootstrap prerequisites](../rom-bootstrap.md#prerequisites),
  [ROM-free setup](../setup.md).

## Symptoms and reproduction

The build completed `generate`, then failed at `configure` with
`setup_error=cmake-failed`. The configure log:

```text
CMake Error at CMakeLists.txt:13 (project):
  Generator
    Visual Studio 17 2022
  could not find any instance of Visual Studio.
```

## Evidence and hypotheses

- The only Visual Studio installed is **Visual Studio Community 2026** (version 18,
  `installationVersion` 18.12). Its only MSVC toolset is 14.52 (platform toolset
  `v145`). The VS 2022 `v143` toolset is not installed.
- `build_from_rom.py` always configures with `-G "Visual Studio 17 2022"`. So do
  `scripts/build/build_launcher.ps1` and `launcher/windows/Setup.ps1`. The
  documented prerequisite and the CI runners (`windows-2022`) use VS 2022.
- `cmake` on PATH is 4.4.5 from the Python user scripts and supports both
  generators. The failure is the missing VS 2022 instance, not CMake.
- The preflight checks `cmake`, `git` and WSL, but not that a VS 2022 instance with
  C++ tools exists. The missing toolchain therefore surfaces only after generation.
- The generated workspace is complete up to `configure`, so the owner can resume
  without regenerating (`--resume-native <workspace>`).

## Attempts and results

| Date | Hypothesis and change/experiment | Result | Decision and evidence |
|---|---|---|---|
| 2026-11-29 | Owner manual build of fork `main` from the USA ROM | `generate` passed; `configure` failed: no Visual Studio 2022 instance | Install the VS 2022 C++ toolset, then resume the existing workspace. |
| 2026-11-29 | `vswhere -all -prerelease` and toolset listing | Only VS 2026 Community with the v145 toolset | Building with VS 2026 or v145 is unqualified for this project. Not attempted. |
| 2026-11-29 | Candidate: `check_visual_studio_2022` preflight before generation | 4 new tests in `tests/build/test_build_vs2022_preflight.py` pass, as do the WSL preflight and ROM bootstrap tests (21 total). On the owner's machine it reports the missing VS 2022 at once | Awaiting the owner's toolset install and resumed build. |

## Actual resolution

Pending. The owner needs one of the following:

- **Visual Studio 2022 Build Tools** (or Community 2022) with the *Desktop
  development with C++* workload. This is the documented, CI-matched toolchain.
- The *MSVC v143 - VS 2022 C++ x64/x86 build tools* component added to Visual
  Studio 2026. This would also need a script change to use
  `-G "Visual Studio 18 2026" -T v143`, which the project has not qualified.

Tooling candidate in `scripts/build/build_from_rom.py`, not yet committed or released:
`check_visual_studio_2022()` runs right after `find_cmake()`, before generation and
also for `--resume-native`. It asks `vswhere` for an instance in
`-version [17.0,18.0)` with `Microsoft.VisualStudio.Component.VC.Tools.x86.x64`,
with no console input and a 60-second limit. If there is none, it stops with
install guidance. Visual Studio 2026 alone is correctly rejected.

## Verification and remaining limits

Unit tests cover a missing installer, VS 2026 only, a failed query and an accepted
VS 2022 instance. No real build has completed yet. After installing the toolset, resume with the same ROM and
`--resume-native` pointed at the generated workspace. A later failure gets its
own entry.

## Lessons for future ports and changes

Check every toolchain the build needs before the long generation step, not only
the tools on PATH. A newer Visual Studio alone does not provide the VS 2022
generator the scripts require.
