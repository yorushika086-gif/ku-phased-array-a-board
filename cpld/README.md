# CPLD glue logic (designed, then abandoned on hardware)

Target device on the verification board: **Lattice MachXO2 LCMXO2-640HC** (TQFP-100).

## What this logic does

`Top.v` (`aboard_cpld_top`) is a **transparent SPI/GPIO bridge**:

- MCU-side SPI + `GLOBAL_TR` / `TX_LOAD_EN` / `RX_LOAD_EN` pass through to one TR group
- `MCU_SPI_MISO` is driven from `SPI_MISO_1` only while CS is low (tri-state otherwise)
- `PSM` is a static level (set from the beamformer datasheet)

`Tb.v` is a functional testbench (fake MCU host + fake TR slave) used with Icarus Verilog before tape-out style Diamond builds.

## Bring-up outcome (honest)

On the assembled board, the CPLD **JTAG TAP was wired to the wrong package pins** (ordinary I/Os instead of the hard TAP). After fly-wire attempts still failed to get a valid Device ID, bring-up **dropped the CPLD path**. The STM32 now drives the TR SPI bus **directly**.

Keep this folder as design history and as a reference for a future board spin that routes JTAG correctly. Do not assume the CPLD bitstream is required for the measurements described in `docs/`.
