# Architecture

## Role

The **A-board** is a Ku-band phased-array **verification** board used ahead of a later front-end revision (B-board). It exercises:

- Subarray TR beamformer ICs (ARW97521)
- On-board combining network and T/R switch path
- Digital control from an STM32

It is **not** a full 1024-element terminal; it is a smaller slice used to learn control, power, and RF behavior.

## RF / array slice

```mermaid
flowchart LR
  ANT["64 antenna ports<br/>8×8"] --> TR["16 × ARW97521<br/>4 ch each"]
  TR --> COMB["16:1 microstrip combine"]
  COMB --> SW["ADRF5030 T/R switch"]
  SW --> COM["Common RF port<br/>2.92 mm"]
  EXTRA["Extra ARW97521<br/>combiner / characterize"] -.-> COMB
```

Same antenna port carries TX and RX (combined at the TR channel). Extra beamformer sites and 2.92 mm jacks exist so a single chip or the combine network can be measured alone.

## Digital control (as designed vs as shipped)

```mermaid
flowchart TB
  MCU["STM32G431CB<br/>SPI1 + GPIO + USART1"] -->|designed| CPLD["MachXO2 CPLD<br/>level shift / fanout"]
  CPLD -->|designed| TRBUS["ARW97521 SPI + LOAD + TR"]
  MCU -->|"bring-up reality"| TRBUS
```

**Designed:** MCU ↔ CPLD (3.3 V bank) ↔ TR digital I/O (2.5 V bank), with CPLD expanding pins.

**Shipped after bring-up:** CPLD programming path was unusable (JTAG pin error); firmware talks to the TR SPI bus from the MCU directly. See `docs/bring-up-log.md` and `cpld/README.md`.

## Power

Board input is **+12 V** at a screw terminal. Dual **TPS65261** bucks generate the digital/RF rails used on the board (including 3.3 V / 2.5 V / 1.2 V class supplies after resistor corrections during bring-up).

## Host PC

UART shell on USART1 (115200 8N1) plus optional Python helpers under `tools/` generate beam patterns and stream shell commands. Phase weights may come from a local spreadsheet the operator maintains (not redistributed here).
