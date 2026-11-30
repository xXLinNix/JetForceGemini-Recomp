# RENDER-VULKAN-SHADOW-FLIP: Character shadows float above the scene on Vulkan

- Severity: moderate to high visual defect. Character shadows are missing from under
  the characters, and a dark shape floats in the air elsewhere. Gameplay is unaffected.
- Status: **candidate**. The cause is identified from source. The build-flag fix and a
  static regression test are in the working tree. It has not been built, and Vulkan
  has not been checked live.
- Reported and last updated (UTC): 2026-11-29.
- Affected versions, execution profile, platform and settings: owner manual
  playtest on Windows with the **Vulkan** renderer. The owner reported the v1.5.1 build;
  region and the remaining video settings are not yet recorded. The cause applies
  only when **Video > Enhancements > Shadows: Enhanced** is selected (introduced in
  v1.5.0), so it affects v1.5.0 and v1.5.1 on Vulkan. Original shadows and D3D12 are
  not affected by this cause.
- Evidence origin: recomp only. This is a renderer defect, not an original-game behavior.
- Native-game decision: not applicable.
- Related: [Enhanced Shadows / GH-046](github-character-shadow-jitter.md),
  [Enhanced shadow environment scope](enhanced-shadow-environment-scope.md),
  `src/renderer/enhanced_shadow.hlsl`, `src/renderer/rt64_enhanced_shadows.hpp`,
  `cmake/renderer/rt64_enhanced_shadows.cmake`, `cmake/renderer/rt64_interpolation.cmake`.

## Symptoms and reproduction

The owner's screenshot shows Juno standing on the orange ground of a jungle level.
There is no shadow under Juno. A dark, flat, soft-edged shape hangs in mid-air in the
distance, over a tree trunk and doorway behind her. The owner described it as shadows
showing up above the character.

The floating shape is horizontally centred on Juno. Vertically, it sits where Juno's
ground shadow would be if reflected about the horizontal centre of the screen: her feet
are about 70% of the way down the frame and the shape about 29%. Expected: the shadow
lies on the ground under Juno.

Not yet recorded: the exact level and room, whether it affects every actor, frame
rate and presentation settings, and whether Shadows is set to Enhanced. The prediction
for each setting is below.

## Evidence and hypotheses

Observed in source (2026-11-29):

1. Enhanced Shadows replace the native receiver decal with the project's own shaders.
   `ReceiverVS` converts screen positions to clip space using D3D's convention
   (`p.xy /= resolution * float2(0.5, -0.5)`). `MaskVS` likewise writes
   `1 - uv.y * 2` into the 512-square light-space height map.
2. RT64 uses the same D3D convention in its own vertex shaders (`RasterVS.hlsl`). For
   Vulkan it compiles **every** vertex shader with `-fvk-invert-y`. At the pinned
   RT64 commit `5473732a822a4423b5696e7cb18fecc425a59875` that flag lives in
   `DXC_VS_OPTS`. The shared `build_shader_spirv_impl` helper adds only
   `DXC_SPV_OPTS` (`-spirv -fspv-target-env=vulkan1.0 -fvk-use-dx-layout`) plus the
   caller's arguments.
3. `cmake/renderer/rt64_enhanced_shadows.cmake` calls that helper with only
   `-E <entry> -T <profile>`. The SPIR-V `MaskVS` and `ReceiverVS` were therefore
   built without `-fvk-invert-y`, while the DXIL builds behave correctly.
4. Effect on Vulkan: the receiver decal is drawn mirrored about the viewport's
   horizontal centre. It keeps its original depth and uses `LESS_EQUAL` with depth
   writes off. Where the mirrored position lands on more distant scenery (sky, far
   trees), the decal passes the depth test and appears floating. Where it lands on
   nearer geometry, it is hidden. The true shadow under the actor is missing in both
   cases. The light-space height map is also mirrored, so the silhouette would be
   reversed front to back.
5. Enhanced Shadows were only reviewed on D3D12. The GH-046 record states that
   "Runtime review here uses D3D12; Vulkan execution ... remain open". The shader
   check (`scripts/verification/test_enhanced_shadow_shader.py`) compiles DXIL only.

Leading hypothesis: the missing `-fvk-invert-y` on the Enhanced Shadows vertex
shaders' SPIR-V build. The screenshot geometry matches the predicted mirror position.

The same omission affects the rain/reticle `BrushVS` in
`cmake/renderer/rt64_interpolation.cmake`, which also writes D3D-convention clip space
(`p * float2(2, -2) + float2(-1, 1)`). No reticle or rain symptom on Vulkan has been
reported; any effect there is predicted, not observed.

Predictions to confirm with the owner's v1.5.1 build, without a rebuild:

- Vulkan with Shadows: **Original** shows normal shadows under characters.
- D3D12 with Shadows: **Enhanced** shows normal shadows.
- Vulkan with Enhanced: the floating shape moves vertically in the opposite direction
  to the camera tilt, mirroring the real shadow.

## Attempts and results

| Date | Hypothesis and change/experiment | Result | Decision and evidence |
|---|---|---|---|
| 2026-11-29 | Read-only source comparison of project shader builds against RT64's own Vulkan vertex shader options | `MaskVS`, `ReceiverVS` and `BrushVS` SPIR-V builds lack `-fvk-invert-y`; RT64 adds it to all of its vertex shaders | Leading hypothesis recorded above. No game run or build was made. |
| 2026-11-29 | Candidate: pass `-fvk-invert-y` to SPIR-V vertex shader builds in both CMake files; pixel shaders unchanged | New static test `tests/renderer/test_vulkan_vertex_shader_flags.py` passes with the change and fails (2 failures) without it | Candidate only. Not compiled with DXC, not run on Vulkan. |
| 2026-11-29 | Owner authorized a guarded renderer build and muted Vulkan check | **Blocked before execution.** The production ledger location and its retained-evidence store are not present on this machine, and this checkout has no `tools/` tree (no ledger junction, no pinned RT64 checkout). The guard therefore cannot be verified. | Nothing was run. No replacement ledger was created and no direct build was made (`AGENTS.md`). The owner needs to restore the ledger or say how guarded execution should proceed on this machine. |
| 2026-11-29 | Owner manual check on the released v1.5.1 build, Vulkan, **Shadows: Original** | Owner reports that Original shadows look normal on Vulkan | Consistent with the hypothesis: the defect is limited to the Enhanced Shadows path. The Enhanced-on-D3D12 and camera-tilt mirror checks have not been reported yet. This does not verify the candidate fix. |
| 2026-11-29 | Owner manual check on the released v1.5.1 build, **D3D12** with **Shadows: Enhanced** | Owner reports that Enhanced shadows look normal on D3D12 | The defect needs both Vulkan and Enhanced Shadows, matching the SPIR-V-only build-flag cause (DXIL is unaffected). The camera-tilt mirror check is still unreported. The candidate fix is not yet built or verified. |

## Actual resolution

Pending. The working-tree candidate makes the project's vertex shaders use the same
Vulkan Y convention as RT64's. DXIL output is unchanged, so D3D12 behavior should
not change.

## Verification and remaining limits

Done: static test of the CMake flags.

Still required before this can be called fixed:

- Owner confirmation of the remaining setting predictions on the released build
  (on 2026-11-29 the owner confirmed Original on Vulkan and Enhanced on D3D12
  look normal; only the camera-tilt mirror check remains).
- A Windows renderer build (`-DJFG_ENABLE_RT64=ON`) through the guarded supervisor,
  confirming DXC accepts the flag and the SPIR-V blobs change while DXIL blobs are
  byte-identical.
- A muted Vulkan run with Enhanced Shadows showing shadows under Juno and other
  actors, plus a D3D12 regression check.
- A reticle/rain check on Vulkan for the `BrushVS` change.
- Owner visual acceptance, then a release.

Reopen if shadows still float on Vulkan with the fix, or if D3D12 output changes.

## Lessons for future ports and changes

- RT64's `build_shader_spirv_impl` does not add RT64's own vertex shader options. Any
  project vertex, domain or geometry shader built for Vulkan must pass
  `-fvk-invert-y` itself (or flip Y in the shader) to match RT64's D3D convention.
  The static test enforces this for CMake files under `cmake/`.
- An enhancement compiled for both DXIL and SPIR-V needs runtime checks on both APIs.
  Compiling for both does not show that both render correctly.
