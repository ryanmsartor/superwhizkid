# Gamate BIOS boot behavior

This document specifies the observed reset, cartridge validation, and transfer behavior of the two
recognized authentic Gamate BIOS revisions.

## Evidence and publication scope

The specification draws on the [local BIOS comparison](BIOS_DIFFERENCE_ANALYSIS.md),
[cartridge header tests](../roms/ROM_HEADER_ANALYSIS.md),
[video hardware measurements](../VIDEO_HARDWARE.md), and controlled Superwhizkid execution.
The pseudocode describes observable conditions, inputs, outputs, and interoperability addresses.
It abstracts instruction ordering, register allocation, private RAM layouts, delay loops, and
drawing primitives. Firmware bytes, listings, binary patches, and embedded artwork remain private.

Execution results apply to the paths exercised in the stated tests. Timing drawn from the emulator
describes instruction boundaries. The publication policy follows the distinction between functional
behavior and program expression in 17 U.S.C. § 102(b) and U.S. Copyright Office guidance on
computer programs, with § 1201(f) as an interoperability reference.

## Shared successful boot path

Both revisions follow this externally visible sequence for recognized commercial cartridges:

```text
on_reset:
    disable or defer normal cartridge callbacks
    initialize the CPU stack and BIOS working state
    initialize display-related state used by the startup sequence
    initialize BIOS timing counters
    allow the periodic interrupt mechanism to begin running

    perform_initial_hardware_and_cartridge_checks()

    if cartridge_protection_exchange_fails:
        enter_revision_specific_failure_path(PROTECTION_FAILURE)

    if cartridge_identity_field_does_not_match:
        enter_revision_specific_failure_path(IDENTITY_FAILURE)

    expected_checksum = cartridge_header.checksum
    observed_checksum = sum_bytes(cartridge[$7000 through $7FFF]) modulo 65536
    if observed_checksum != expected_checksum:
        enter_revision_specific_failure_path(CHECKSUM_FAILURE)

    present_startup_logo_and_delay()

    leave BIOS-managed machine state ready for cartridge execution
    transfer_control_to_cartridge($6020)
```

The names `perform_initial_hardware_and_cartridge_checks` and
`present_startup_logo_and_delay` intentionally hide drawing primitives, delay-loop construction,
and private working variables. Those implementation details are not necessary to state the boot
contract.

The checksum range is fixed and does not cover the complete cartridge. The identity comparison ends
at cartridge address `$601D`; bytes `$601E-$601F` are not part of that comparison. Successful boot
always transfers through `$6020`, whose commercial cartridge contents are an absolute jump to the
game's real entry point.

### Low-RAM entry contract

Boot establishes a small cartridge-visible low-RAM ABI rather than an opaque RAM image. The
canonical byte-by-byte entry policy, authentic values, perturbation results, and cartridge consumers
are specified in [`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md). Replacement-firmware
startup requirements are summarized in
[`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md). This boot document intentionally
does not duplicate those tables.

## Cartridge-protection exchange

The protection check can be represented without reproducing its firmware implementation:

```text
cartridge_protection_exchange:
    transmit the documented cartridge-unlock identifier through the protection interface
    receive the protection reply one bit at a time

    if the assembled reply is not the expected hardware response:
        return FAILURE

    mark cartridge ROM as accessible
    return SUCCESS
```

This describes the protocol boundary, not the original loop structure. Superwhizkid models the
measured interface independently: the identifier is sent serially, the expected reply is `$47`, and
normal cartridge reads become available only after a successful exchange.

## Revision-specific startup selection

The revisions share their reset entry at `$FC0D`, but differ in how one early cartridge-startup path
is selected:

```text
select_startup_path(revision, hardware_status, cartridge):
    if hardware_status selects the ordinary protected path:
        continue with protection and validation

    if revision is UMC_NCR:
        if cartridge.format_marker_at_$6002 == $01:
            use the UMC direct validation path
        else:
            install the small startup trampoline in RAM
            execute the RAM trampoline

    if revision is BIT_CORPORATION:
        initialize the callback/control flag explicitly
        install the BIT startup trampoline in RAM
        execute the RAM trampoline
```

The meaning of every possible hardware-status value is not yet established. The pseudocode states
only the branch distinction observed in the two images. The `$01` comparison establishes a
firmware-recognized marker, not a general version or region numbering system.

The BIT revision initializes the callback/control flag at an additional point later in this startup
area. Both revisions nevertheless reach the same successful cartridge-facing state for the tested
commercial corpus.

## Failure behavior

Failure handling is less completely characterized than successful boot:

```text
enter_revision_specific_failure_path(reason):
    if revision is BIT_CORPORATION:
        write zero to hardware address $5900

    remain in the failure behavior selected for reason
    do not transfer control to cartridge entry $6020
```

The BIT revision factors two such paths into routines at `$FF00-$FF17`; the UMC revision keeps the
corresponding loops inline. The purpose of `$5900` is unknown. It must not be described as an LCD,
interrupt, or other control register without new hardware evidence. This abstraction also does not
claim that all failure reasons produce the same display, bus activity, or loop.

## Runtime interrupt contract

Successful boot installs the resident IRQ and NMI wrappers. The
[runtime API](BIOS_RUNTIME_API_ANALYSIS.md#cartridge-facing-interrupt-abi) defines how they update
state, dispatch cartridge callbacks, and return. The
[revision comparison](BIOS_DIFFERENCE_ANALYSIS.md#interrupt-vectors-and-wrappers) lists their vectors.

### Boot-time runtime-ABI initialization

| State | Successful-boot action |
| --- | --- |
| Callback enable, RAM `$00C` | Set to `$01` immediately before cartridge entry. Zero disables callbacks; any nonzero value enables them. |
| Periodic counter, RAM `$00E-$011` | Maintained as a big-endian 32-bit IRQ counter and exposed at the boot-derived entry phase. |

See the [entry RAM analysis](BIOS_ENTRY_RAM_ANALYSIS.md) for per-title access evidence and
phase sensitivity.

## Successful entry state

Controlled execution of the same cartridge under both BIOSes found identical RAM and VRAM contents,
scroll registers, LCD control, mapper state, and IRQ phase at `$6020`. The BIT path took two more
instructions and 29 more CPU cycles, so it reached cartridge entry 58 master clocks later. The
remaining difference is oscillator/display/audio phase rather than initialized memory content.

The [replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md#entry-state-reference) records the broader
boundary sweep and its implications for BIOS-free startup.

## Open questions

- The hardware meaning of `$5900`.
- Complete semantics for every startup hardware-status branch.
- Whether uses of nonzero callback-flag values elsewhere go beyond the wrapper's boolean test.
- The purpose of opaque UMC-only regions replaced by fill in the Bit revision.
