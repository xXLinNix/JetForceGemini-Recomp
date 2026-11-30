# DISPLAY-ULTRAWIDE: No ultrawide (wider than 16:9) presentation

- Severity: limitation / feature request. No defect in existing behavior.
- Status: **deferred by the owner** (2026-11-29): the game stays at 16:9 for now
  and 21:9 may be revisited later. Design assessment only; no code change, build or run.
- Reported and last updated (UTC): 2026-11-29.
- Affected versions, execution profile, platform and settings: all released
  builds on Windows; any display wider than 16:9 (21:9, 32:9).
- Evidence origin: recomp source review only.
- Native-game decision: optional enhancement. The original 4:3 and in-game 16:9
  options must keep their current behavior when it is off.
- Related: [cinematic aspect / DISPLAY-002](opening-village-and-cutscene-aspect.md),
  [widescreen pointer and aim / DISPLAY-001](widescreen-pointer-and-airborne-aim.md),
  [Floyd widescreen aim bounds](floyd-widescreen-aim-bounds.md),
  [widescreen pause border](widescreen-pause-border.md).

## Current behavior (source, 2026-11-29)

- The game's own Options widescreen setting selects a 320x180 canvas instead of
  320x240. `src/boot/native/live_frontend.cpp` detects the canvas and posts
  `LiveRt64Window::kAspectMessage` with 320x180 or 320x240.
- `src/boot/native/live_window.cpp` stores that as the `JfgGameAspectWidth` and
  `JfgGameAspectHeight` window properties and resizes a top-level window to it.
  `launcher/native/frontend_win32.cpp` (`renderViewport`, via `game_viewport`)
  letterboxes or pillarboxes the render window to 4:3 or 16:9 inside the launcher.
  An ultrawide monitor therefore shows the 16:9 image with side bars.
- `src/renderer/rt64_shell.cpp` sets RT64's refresh-rate options but not its
  aspect options, so RT64 keeps `AspectRatio::Original`. The pinned RT64
  (`5473732a`) offers `Original`, `Expand` and `Manual` plus `aspectTarget`, and
  separate `extAspectRatio`/`extAspectTarget` for extended-GBI viewports.

## What ultrawide needs

1. **Wider 3D view.** RT64 must widen the horizontal projection to the window
   aspect (Expand or Manual target). JFG draws through the project's F3DDKR
   handlers in `src/renderer/rt64_f3ddkr.cpp`, so it is unconfirmed whether RT64's
   aspect adjustment reaches these projections. It also has to hit only the
   perspective world camera, not orthographic 2D or reflection passes.
2. **Edge culling.** The game decides what to draw for its own 4:3 or 16:9 view.
   Its CPU-side visibility checks and the `G_CULLDL` (0xBE) handler
   (`cull_display_list`) would leave rooms and actors missing or popping at the
   new side areas. Widening them means guest-code patches, and these may touch
   game logic: if anything activates, animates or spawns only when on screen,
   timing and AI could change. This is the main parity risk and must stay opt-in.
3. **2D placement.** HUD, ammo, health, radar, menus, the pause frame, fades,
   cinematic bars and full-screen fills are drawn for a 320-wide canvas. They need
   per-element alignment (left/centre/right anchors, like RT64's extended-GBI
   rectangle alignment) or they will stay centred, or stretch, with gaps at the sides.
4. **Project overlays that assume the game canvas.** Pointer and reticle mapping,
   the Modern camera aim bounds, rain/reticle brushes (fixed 320x240 in
   `rain_overlay.hlsl`), blur history, Enhanced Shadows screen positions,
   frame interpolation (camera matching in `presentation_identity.hpp`), the
   live map and support screenshots.
5. **Settings and window.** A Video setting such as *Aspect: Game / Expand*
   (Original stays the default), no forced 4:3/16:9 resize while it is on, and
   pillarboxing kept for scenes that must stay narrow (FMV-like cinematics, menus
   that cannot be extended).

## Proposed approach

Each stage needs its own records and guarded validation. None is authorized by
this record.

1. Prototype: set RT64 `aspectRatio = Expand` behind a developer setting and
   capture USA gameplay at 21:9 to see what RT64 already does with F3DDKR
   projections, culling gaps and 2D.
2. Fix the projection path in the F3DDKR handlers if needed, limited to the
   world camera.
3. Find the game's frustum and visibility tests by guest-code analysis. Widen the
   draw-culling only, and prove with Original-mode replays that simulation
   (actor activation, AI, RNG) is unchanged.
4. Add HUD/menu alignment per element, starting with the gameplay HUD.
5. Update the project overlays listed above, then add the setting, the launcher
   viewport and the docs.

Owner decision (2026-11-29): target **21:9 only**. 32:9 is out of scope. That
favours a fixed `Manual` aspect target over `Expand` to the window, so wider
windows keep side bars rather than stretching further.

The owner then deferred the feature (2026-11-29): stay at 16:9 for now and look
at 21:9 later. Owner decisions (2026-11-29, still deferred):
- Cinematics stay at 16:9 (pillarboxed on a 21:9 display).
- The HUD must not stretch. A stretched-HUD interim is not acceptable; see
  [HUD alignment](#hud-alignment-investigation).

## HUD alignment investigation

Source review, 2026-11-29. No code change, build or run.

### How the HUD is drawn

- The gameplay HUD is not drawn as RDP texture rectangles. Each sprite (weapon
  panel, ammo digits, health, lives, weapon pad) is a pair of F3DDKR triangles in
  an **orthographic** projection, drawn through the project's handlers
  (`dma_matrix`, `dma_vertex`, `dma_triangles` in `src/renderer/rt64_f3ddkr.cpp`).
- `identify_overlay_sprites` already recognises these quads after the frame is
  built. For interpolation it tags them with the `HUDQ` key (`0x48554451`): slot,
  texture address, scissor and corners. It also groups sprites that share one
  scissor, such as the scrolling weapon list. That runs after submission, so it can
  inform but not drive draw-time placement.
- Menus use real texture rectangles (`G_TEXRECT`/`G_TEXRECTFLIP`, routed through
  `menu_icon_texrect`) and fill rectangles (`G_FILLRECT`) for fades and backgrounds.
- The project's own HUD additions, the weapon shortcut pad and the cutscene skip
  prompt, are drawn by `draw_native_hud_texture` with host-computed positions
  (`weapon_pad_center_x`).
- In the game's 16:9 mode the game itself widens HUD texels horizontally
  (`src/boot/native/weapon_hud_scope.hpp`). 21:9 must start from that mode, so
  the HUD's own proportions are already authored for 16:9.

### What RT64 provides (pinned `5473732a`)

RT64's extended state can anchor 2D content to a screen edge when the output is
wider than the game's canvas, instead of centring or stretching it:

- `RSP::setViewportAlign(origin, offx, offy)`: anchors triangles drawn with a
  viewport (our orthographic HUD quads). `pushViewport`/`popViewport` save and
  restore it.
- `RDP::setRectAlign(ExtendedAlignment)` and `setScissorAlign`: the same for texture
  rectangles, fill rectangles and scissors.
- Origins are `G_EX_ORIGIN_LEFT`, `G_EX_ORIGIN_CENTER`, `G_EX_ORIGIN_RIGHT` and
  `G_EX_ORIGIN_NONE`.

Games normally reach these through extended display-list commands
(`gEXSetViewportAlign`, `gEXSetRectAlign`). Here the HUD already passes through
our C++ handlers, so they can call the RT64 state functions directly. No guest
code or ROM display-list patch is needed for 2D placement.

### Proposed approach

1. **Classify at draw time.** In `dma_triangles`, when the current projection is
   orthographic and 21:9 is active:
   - Take the sprite's native screen bounds from the loaded matrix and vertices.
     These are four vertices per quad, a cheap CPU transform.
   - Choose LEFT, CENTER or RIGHT from where the element sits on the 320-wide
     canvas: left third, middle or right third.
   - Call `setViewportAlign` before the triangles and restore it afterwards.
   - An element (for example the ammo panel: icon, digits and frame) is decided
     once per scissor group or display-list call, so its parts never split.
2. **Override table.** Add a small per-region table, keyed like the existing `HUDQ`
   identity (texture address plus slot), for elements the position rule gets
   wrong: anything that slides in from an edge, spans the centre, or must stay
   centred whatever its position. USA, PAL and JP addresses differ, so each needs
   its own entries, which the bundle hashes already pin.
3. **Leave the rest alone.**
   - Menus, pause pages and dialogue stay CENTER, i.e. pillarboxed at 16:9.
   - Full-screen fades and flashes (`G_FILLRECT`, or quads covering the whole
     canvas) use NONE or a full-width scissor, so they cover the whole 21:9 screen.
   - Cinematics stay 16:9 (owner decision), so their bars and 2D stay centred.
4. **Our own overlays.** Give `draw_native_hud_texture` the same left/right anchor
   (the weapon shortcut pad), and update mouse pointer mapping and the live reticle
   to the 21:9 viewport.
5. **The aiming reticle needs its own check.** It is placed from the game's 3D
   aim, so it has to follow the widened projection, not an edge anchor. This
   belongs to the projection work, not the HUD table.

### Risks and checks

- Frame interpolation matches HUD sprites by their screen corners (the `HUDQ`
  key and `match_sprite_clips`). Anchoring must be applied the same way to both
  interpolation endpoints, or a sprite will jump the first frame it is anchored.
- Elements drawn at fractional positions or with shared scissors, such as the
  weapon list, must move as a group to keep their clipping.
- Split-screen multiplayer uses several viewports. Its HUD should anchor within
  each player's viewport, or the feature should stay single-player at first.
- Validation: muted USA, PAL and JP runs at 21:9 and 16:9. The 16:9 output must stay
  pixel-identical with the feature off. Screenshots of every HUD state (each
  weapon, low health, lives, Floyd, Tribal counter, prompts) are compared against
  an element list before owner review.

## Attempts and results

| Date | Hypothesis and change/experiment | Result | Decision and evidence |
|---|---|---|---|
| 2026-11-29 | Source review of the aspect path and pinned RT64 options | The aspect is locked to the game canvas (4:3 or 16:9); RT64 aspect is left at Original | Design assessment above. No build or run. |
| 2026-11-29 | Source review of HUD drawing and RT64 alignment state | The HUD is orthographic triangle pairs drawn through our F3DDKR handlers; RT64 offers viewport, rectangle and scissor edge alignment that those handlers can call directly | [HUD alignment](#hud-alignment-investigation) approach recorded. No build or run. |

## Actual resolution

Not started.

## Verification and remaining limits

Nothing implemented or verified.

## Lessons for future ports and changes

Expanding the picture is the easy part. The cost is in game-side culling, which
affects parity, and in every 2D element and project overlay that assumes a
320-wide canvas.
