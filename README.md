# superwhizkid

superwhizkid is an accuracy-first emulator for the Bit Corporation Gamate handheld, with
additional quality of life and presentation options. This repo provides a standalone emulator and debugger, a libretro core,
headless probing and validation tools, and a high level language for authoring homebrew.

The emulator includes cartridge protection and banking, progressive four-shade LCD refresh,
stereo AY-3-8910 audio, controller input, save states, and two-player Gamate link-cable play
through the libretro Netpacket interface. Its NMOS 6502-compatible CPU has been validated with
focused tests and the Klaus Dormann functional test. Hardware research, comparison sources, and 
known uncertainties are recorded in [`docs/SOURCES.md`](docs/SOURCES.md).

## Libretro Core

Gamate emulation can use `gamate_bios_umc.bin` or `gamate_bios_bit.bin` from the frontend's system
directory. The independently authored SWK replacement BIOS is embedded in the core as a fallback
and can be selected directly. It has broad tested cartridge compatibility; timing, full playthrough,
and link behavior have not been established for every case.
The core accepts `.bin` and `.gam` cartridges directly, or a `.zip` archive containing one of them.
No commercial BIOS or game images are included with superwhizkid.

### Default Controls

These are the core’s default libretro inputs; frontends can remap them.

| Input | Action |
|---|---|
| D-pad / left stick | Move up, down, left, or right. |
| A / B | Gamate A / B buttons |
| Start / Select | Gamate Start / Select |
| L3 / R3 | Decrease / increase contrast by one level |
| Hold R2 | Fast-forward, if supported by the frontend; disabled during link sessions |

### Core Options

Defaults generally favor machine emulation accuracy. The following options can be adjusted to enable
quality of life features or change presentation.

| Option | Values (default in **bold**) | Description |
|---|---|---|
| Palette | **Original**, Auto, Gamate LCD, Greyscale, RGB, Custom | Auto selects a unique palette for each game by checking the ROM's CRC32; unknown or unconfigured CRCs use Original. Gamate LCD is an interpretation of the physical panel. Custom reveals RGB565 controls for all four shades and maximum-contrast ink. |
| Contrast | 1–16 (**8**) | Adjusts ink contrast. L3/R3 also change it during play. |
| Audio Output | **Stereo**, Mono, Built-in Speaker | Selects stereo, mono, or an estimated built-in-speaker sound. |
| Catch quick taps | **Off**, On | Holds button presses until the game next reads input. May help in games whose code reads input sparsely. |
| LCD Ghosting | **Off**, Very light, Light, Medium, Strong, Very strong | Applies an estimated slow-panel response. |
| Redraw Flicker Reduction | **Off**, Auto, 1 Frame, 2 Frames, 3 Frames | Auto selects the per-ROM setting by CRC32; unknown or unconfigured CRCs use 1 Frame. This setting reduces the frequent redraw flashes that are apparent in many games, but may delay genuine lightening changes. |
| Debug: Display Full Framebuffer | **Off**, On | Shows the raw 256×256 two-plane bitmap, with wrapped viewport and fixed-window outlines. |
| BIOS Priority | **UMC**, Bit, SWK | UMC/Bit fall back to each other, then the built-in SWK BIOS. Selecting SWK always uses the built-in copy. Reload content to apply. |
| Skip BIOS intro | **Off**, On | Runs the BIOS logo sequence instantly at power-on and reset. |
| Local Two-Player Mode | **Off**, On | Runs two synchronized, cable-connected Gamates in one core instance, with controller port 1 for Gamate 1 and port 2 for Gamate 2. Requires a core restart to apply. |
| Screen | **Gamate 1**, Gamate 2, Side by Side, Head to Head | Chooses which local two-player screen or screens to display; audio follows Gamate 1 in composite views. |
| Composite View Controls | **One Pad (specialized)**, Two Pads (standard) | Chooses the dedicated one-controller mappings or standard Gamate controls on separate controller ports for composite views. Applies live. |

### Link Cable support

The core supports local two-player play with two synchronized Gamates, as well as a remote link
through RetroArch Netplay. Both consoles in a link session run the same game and core build.

#### Local two-player mode

Set **Local Two-Player Mode** to **On** to run two cable-connected Gamates in one core instance.
This option takes effect after restarting the core. In the **1P** and **2P** views, each Gamate
uses its own controller port (P1 on port 1, P2 on port 2). Composite views use the controller
assignment selected by **Composite View Controls**. The **Screen** option
chooses what is shown:

| Screen | Display | Audio |
|---|---|---|
| **1P** | Gamate 1 | Gamate 1 |
| **2P** | Gamate 2 | Gamate 2 |
| **Side by Side** | Both screens, upright | Gamate 1 |
| **Head to Head** | Both screens rotated toward one another | Gamate 1 |

In the **1P** and **2P** views, each controller uses the default controls listed above for its
respective console. **Composite View Controls** defaults to **One Pad (specialized)**, using the
mappings below on controller port 1. Set it to **Two Pads (standard)** to use the normal Gamate
controls on port 1 for P1 and port 2 for P2. Directions below describe the physical controller
input and the resulting Gamate input. RetroArch's X/Y labels refer to the controller's face buttons
in their usual SNES arrangement.

##### Side by Side controls

| Player | Controller input | Gamate action |
|---|---|---|
| P1 (port 1) | D-pad or left stick | D-pad directions |
| P1 | L1 | B |
| P1 | L2 | A |
| P1 | L3 | Start |
| P1 | Select | Select |
| P2 (One Pad: port 1; Two Pads: port 2) | X / B / Y / A | Up / Down / Left / Right |
| P2 (One Pad: port 1; Two Pads: port 2) | Right stick | D-pad directions |
| P2 (One Pad: port 1; Two Pads: port 2) | R1 | B |
| P2 (One Pad: port 1; Two Pads: port 2) | R2 | A |
| P2 (One Pad: port 1; Two Pads: port 2) | R3 | Start |
| P2 (One Pad: port 1; Two Pads: port 2) | Start | Select |

##### Head to Head controls

The displays rotate P1 clockwise and P2 counterclockwise. The direction mappings follow those
rotations so pushing toward the top of either rotated display moves toward the top of that Gamate's
logical screen.

| Player | Controller input | Gamate action |
|---|---|---|
| P1 (port 1) | D-pad Up / Right / Down / Left | Left / Up / Right / Down |
| P1 | Left stick up or down | A |
| P1 | Left stick left or right | B |
| P1 | L3 | Start |
| P1 | Select | Select |
| P2 (One Pad: port 1; Two Pads: port 2) | Right stick Left / Up / Right / Down | Up / Right / Down / Left |
| P2 (One Pad: port 1; Two Pads: port 2) | X | A |
| P2 (One Pad: port 1; Two Pads: port 2) | A | B |
| P2 (One Pad: port 1; Two Pads: port 2) | R3 | Start |
| P2 (One Pad: port 1; Two Pads: port 2) | Start | Select |

With **One Pad (specialized)**, L3/R3 are assigned to Start, so the contrast shortcuts are disabled.
In Side by Side, R2 is P2’s A button and fast-forward is unavailable. In Head to Head, holding R2
on port 1 activates fast-forward when available. **Two Pads (standard)** uses the usual Gamate
controls and keeps the contrast shortcuts and fast-forward available on port 1.

#### Remote Netplay

For remote link play, host or join a standard RetroArch Netplay room. The transport accepts one
remote peer and requires a frontend implementing libretro's Netpacket interface.

## Standalone frontend (in progress)

Build with SDL2 enabled, then launch the frontend:

```sh
./build/superwhizkid-standalone [--conf FILE] [--opt FILE] [--bios BIOS] [--game CARTRIDGE] [--record-input FILE] [--linked] [--mem-map [dense]] [--vram-map] [--sys-state] [--lcd-uart-ay]
```

All arguments are optional. Relative paths use the current working directory.

| Argument | Purpose |
| --- | --- |
| `--conf FILE` | Standalone preferences file |
| `--opt FILE` | Shared options file using libretro-compatible keys |
| `--bios BIOS` | BIOS file; the embedded SWK BIOS is used if omitted or invalid |
| `--game ROM` | Cartridge to load at startup; without it, the game browser opens |
| `--record-input FILE` | Record controller input for offline replay; requires `--game` and a new file. See [input recording and replay](docs/INPUT_RECORDING_AND_REPLAY.md) |
| `--linked` | Run two synchronized Gamates with the same cartridge and BIOS, cable-linked and displayed side by side |
| `--mem-map [dense]` | Open the CPU memory map at startup; `dense` starts in condensed mode. This overrides saved map settings for this run |
| `--vram-map` | Open the VRAM map at startup, overriding its saved setting for this run |
| `--sys-state` | Open the system-state panel at startup, overriding its saved setting for this run |
| `--lcd-uart-ay` | Open the LCD/UART/AY panel at startup, overriding its saved setting for this run |

By default, configuration files are stored under `$HOME/.superwhizkid/`:

| File | Contents |
| --- | --- |
| `superwhizkid.conf` | BIOS selection, last ROM directory, volume, mute state, window scale, player 1 and player 2 keyboard bindings, CPU map visibility/density, VRAM map visibility, system-state panel visibility, and LCD/UART/AY panel visibility |
| `superwhizkid.opt` | Shared `superwhizkid_*` options and custom palette channels |

The directory and files are created when missing. Preference changes are saved automatically.

Linked mode can also be enabled persistently with `superwhizkid_dual_mode = "on"` in
`superwhizkid.opt`. Player 1 uses the bindings in the Controls menu. Player 2 defaults to W/A/S/D
for directions, J/K for A/B, Space for Start, and Left Shift for Select; its `player2_keyboard_*`
bindings can be changed in `superwhizkid.conf`. Audio follows player 1. Linked mode disables
tap-latch processing so both machines retain the same controller behavior, and it cannot be combined
with one-machine input recording.

The in-window menus provide game loading and BIOS selection, keyboard controls, video and audio
settings, window scaling, fullscreen, and a custom palette editor. The game browser loads `.bin`
and `.gam` cartridges, and can load the first `.bin` or `.gam` cartridge inside a `.zip` archive.
The BIOS browser shows directories and files with the expected BIOS size.
The Game menu's State submenu provides five runtime save slots and five load slots for the active cartridge.
Both pause the current game while open. A selected BIOS takes effect on the next reset. Debug provides
the full-framebuffer view, a scrollable CPU memory map with an optional condensed view, a scrollable
VRAM map, and independent system-state and LCD/UART/AY panels above and below the game. Each panel
can be toggled and configured independently; both occupy the center between the maps when those are enabled. The
VRAM map highlights the visible scroll area in red and fixed window rows in yellow. Manual debug-view
changes are saved to the preferences file; command-line overrides are not.

| Default key | Action |
| --- | --- |
| Arrow keys | Directional controls and browser navigation |
| X / Z | A / B; in the browser, A accepts and B goes back |
| Enter / Right Shift | Start / Select; Enter and Space accept in the browser |
| W / Q | Increase / decrease contrast |
| P / F2 | Pause / reset |
| F10 / F11 | Open Game menu / toggle fullscreen |
| Escape | Close an open menu; show the quit prompt |

Use **Controls → Keyboard** to remap the Gamate buttons, directions, and contrast shortcuts.
Browser navigation follows the remapped directions, A, and B. Remappings are saved in
`superwhizkid.conf`.

## Research and Development

In addition to building the best dang Gamate emulator around, this project also
focuses on targeted research on understanding the Gamate hardware and software.

Current research revolves around implementing an open-source, clean room boot firmware replacement
that is 100% compatible across the library. See the `docs/` folder for work that has been done
so far in this area. The [SWK BIOS replacement](docs/bios/BIOS_REPLACEMENT_ANALYSIS.md)
is embedded in the libretro core and can be selected as SWK. The core does not load external SWK BIOS
files, so an older development image cannot override the embedded version.

Future lines of research and development will hopefully allow us to create tools to make homebrewing
for this system more feasible.

## Build

```sh
cmake -S . -B build
cmake --build build -j
ctest --test-dir build --output-on-failure
```

The libretro core is produced as `build/superwhizkid_libretro.so`. 

To build and run the test suite with GCC/Clang coverage instrumentation, add
`-DSUPERWHIZKID_ENABLE_COVERAGE=ON`. Enable `SUPERWHIZKID_STANDALONE` to include the SDL UI tests.
The build writes `.gcda` coverage data beside its object files after tests run. For example, report
the shared presentation tests with:

```sh
gcov -b -c -o build-coverage/CMakeFiles/gamatepresentationtest.dir/tests/presentationtest.c.gcda \
	tests/presentationtest.c
```

To build the standalone frontend, install the SDL2 development package and enable its CMake option:

```sh
cmake -S . -B build -DSUPERWHIZKID_STANDALONE=ON
cmake --build build --target superwhizkid-standalone
```

For local compatibility testing with legally obtained images:

```sh
tools/gamate-sweep.sh /path/to/gamate/files 1000 build/gamateboot
```

## Releases

The manual **Build draft release** GitHub Action creates a draft release with separate assets:
`superwhizkid.zip` contains the spruce-compatible ARMHF and ARM64 cores and their info file;
`superwhizkid.arm32` and `superwhizkid.arm64` are the standalone frontends;
`gamate_bios_swk.bin` is the independent SWK replacement BIOS; and `whizlang-<version>.zip`
contains the WhizLang compiler, libraries, examples, documentation, and VS Code extension.
The WhizLang bundle records the shared version, source commit, release tag, and SHA-256 of the
matching SWK BIOS. It includes build and editor-installation instructions.
After downloading a standalone executable, mark it executable if needed, for example
`chmod +x superwhizkid.arm64`.

Supply a release tag when invoking the workflow. After both core builds, BIOS validation, and
architecture/ABI checks pass, it creates or replaces that tag and uploads the assets to a draft
GitHub release.

## Screenshots of the emulator in action

<table>
  <tr>
    <td align="center">
      <img src="docs/images/Baseball.png" width="160" alt="Baseball"><br>
      <strong>Baseball</strong>
    </td>
    <td align="center">
      <img src="docs/images/Basketball.png" width="160" alt="Basketball"><br>
      <strong>Basketball</strong>
    </td>
    <td align="center">
      <img src="docs/images/Bomb%20Blaster.png" width="160" alt="Bomb Blaster"><br>
      <strong>Bomb Blaster</strong>
    </td>
    <td align="center">
      <img src="docs/images/Box%20Forum.png" width="160" alt="Box Forum"><br>
      <strong>Box Forum</strong>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/images/Brick%20Blaster.png" width="160" alt="Brick Blaster"><br>
      <strong>Brick Blaster</strong>
    </td>
    <td align="center">
      <img src="docs/images/Cube%20Up.png" width="160" alt="Cube Up"><br>
      <strong>Cube Up</strong>
    </td>
    <td align="center">
      <img src="docs/images/Dino%20Ball.png" width="160" alt="Dino Ball"><br>
      <strong>Dino Ball</strong>
    </td>
    <td align="center">
      <img src="docs/images/GP%20Race.png" width="160" alt="GP Race"><br>
      <strong>GP Race</strong>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/images/Jewelriss.png" width="160" alt="Jewelriss"><br>
      <strong>Jewelriss</strong>
    </td>
    <td align="center">
      <img src="docs/images/Kiki%20Inland.png" width="160" alt="Kiki Inland"><br>
      <strong>Kiki Inland</strong>
    </td>
    <td align="center">
      <img src="docs/images/Punk%20Boy.png" width="160" alt="Punk Boy"><br>
      <strong>Punk Boy</strong>
    </td>
    <td align="center">
      <img src="docs/images/Robin%20Hood.png" width="160" alt="Robin Hood"><br>
      <strong>Robin Hood</strong>
    </td>
  </tr>
</table>

---

Game screenshots are included solely to demonstrate emulator functionality. All game titles, characters, artwork, and other game content remain the property of their respective copyright holders. This project is not affiliated with or endorsed by those rights holders. 

---

### Debug view: full 256x256 framebuffer output

<table>
  <tr>
    <td align="center">
      <img src="docs/images/debug-view/Kill%20Shot.png" width="256" height="256" alt="Kill Shot"><br>
      <strong>Kill Shot</strong>
    </td>
    <td align="center">
      <img src="docs/images/debug-view/Nightmare%20of%20Santa%20Claus.png" width="256" height="256" alt="Nightmare of Santa Claus"><br>
      <strong>Nightmare of Santa Claus</strong>
    </td>
  </tr>
</table>

With `Debug: Display Full Framebuffer` enabled, the emulator outputs the complete 256x256 framebuffer, allowing for a look behind the scenes of the rendering process. The main scrollable display area shows with a red border; non-scrolling window areas show with a yellow border. Anything outside these bounds would not normally be visible on the screen.

## Provenance and license

superwhizkid began development inside a fork of armNES, but its Gamate implementation was authored
by Ry as an independent emulator. External research and comparison implementations were used as
documented sources, never copied as implementation text.

The project is licensed under the GNU General Public License, version 2 or (at your option) any
later version. See [`LICENSE`](LICENSE). Included third-party interface material retains its own
copyright notice.


## Support the author

The superwhizkid project is, and will remain indefinitely, free and open source. 

That said, if you like my work and would like to support it, donations are welcome. 

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/H2H7BO8ZE)
