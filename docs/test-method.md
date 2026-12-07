# Test method outline (sanitized)

Instruments and procedures used during verification. **No raw plots or full numerical tables are published here.**

## Hardware under test

- Active verification boards (several copies of the same design)
- Companion **passive** boards for feed / combine / antenna structures
- Vendor ARW97521 demo board for baseline SPI/RF checks

## Lab setup

- Bench DC supply into the +12 V terminal
- STM32CubeIDE / Programmer for MCU flash; Lattice Diamond was used while CPLD bring-up was still attempted
- Keysight VNA for conducted S-parameters on 2.92 mm interfaces
- Signal generator + spectrum analyzer when needed for active checks
- PC UART (or board USB-UART) for the shell / Python scripts
- University anechoic chamber for a limited set of receive pattern cuts

## Typical sequence

1. **Power only** — confirm buck rails before depending on digital I/O.
2. **MCU** — SWD attach, flash shell firmware, heartbeat on UART.
3. **Digital to TR** — after CPLD was dropped, SPI write/read on characterize sites first, then array addresses.
4. **Passive networks** — VNA insertion loss / isolation / match on the companion passive board.
5. **Active conducted** — common-port match; TX and RX transfer with commanded phase/atten; θ/φ beam tables from the host tool.
6. **Chamber (subset)** — receive pattern vs commanded θ at a few Ku RX frequencies; treat results as engineering data, not a datasheet claim.

## Reporting hygiene

When you publish your own plots later, strip lab inventory numbers, cable asset IDs, and any customer/project codenames. Keep calibration state and reference planes in the caption.
