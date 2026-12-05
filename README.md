# superwhizkid

superwhizkid is an accuracy-focused emulator for the Bit Corporation Gamate handheld with
additional quality of life and presentation options. This repo provides a standalone emulation
library in C, a libretro core, and headless probing and validation tools.

The emulator includes cartridge protection and banking, progressive four-shade LCD refresh,
stereo AY-compatible audio, controller input, save states, and two-player Gamate link-cable play
through the libretro Netpacket interface. Its NMOS 6502-compatible CPU has been validated with
focused tests and the Klaus Dormann functional test. Hardware research, comparison sources, and 
known uncertainties are recorded in [`src/gamate/SOURCES.md`](src/gamate/SOURCES.md).

## Libretro Core

Gamate emulation can use `gamate_bios_umc.bin` or `gamate_bios_bit.bin` from the frontend's system
directory. The independently authored SWK BIOS is embedded in the core as a fallback and can be
selected directly. It remains experimental and has broad compatibility across the library.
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

### Link Cable support

For link play, both players run the same game and core build, then host or join a standard RetroArch
netplay room. The transport accepts one remote peer and requires a frontend implementing libretro's
Netpacket interface.

## Research and Development

In addition to building the most accurate and enjoyable Gamate emulator around, this project also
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

For local compatibility testing with legally obtained images:

```sh
tools/gamate-sweep.sh /path/to/gamate/files 1000 build/gamateboot
```

## Releases

The manual **Build and package cores** GitHub Action builds spruce-compatible ARMHF and ARM64
libretro cores and the independent experimental `gamate_bios_swk.bin`. Supply a release tag when
invoking it; after both core builds, BIOS validation, and architecture/ABI checks pass, it creates
or replaces that tag and uploads a combined package to a draft GitHub release.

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
