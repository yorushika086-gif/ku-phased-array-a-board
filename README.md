# Ku-band phased-array A-board (verification)

Student / lab verification board for a **Ku-band** phased-array RF front-end slice: **64 antenna channels (8×8)**, **ARW97521** beamformer ICs, and an **STM32G431** UART/SPI control shell.

> Status: engineering bring-up and measurements on assembled boards — not a product release and not a claim of production specs.

## One-liner

STM32-controlled Ku verification board (64-ch / 8×8 ARW97521) with CPLD design history, host tools, and honest bring-up notes.

## Block diagram (conceptual)

```mermaid
flowchart LR
  subgraph digital
    MCU[STM32G431CB]
  end
  subgraph rf
    TR[16× ARW97521 subarray TR]
    COMB[16:1 combine]
    SW[ADRF5030]
    ANT[64 antenna ports]
  end
  MCU -->|SPI + LOAD + TR| TR
  ANT --> TR --> COMB --> SW --> COM[2.92 mm common port]
```

Power enters at **+12 V**; dual bucks feed the digital/RF rails. Extra beamformer sites support single-chip characterization.

## What shipped vs what changed

| Topic | Designed | After bring-up |
| --- | --- | --- |
| Digital path | MCU → MachXO2 CPLD → TR SPI (3.3 V / 2.5 V) | **CPLD abandoned** (JTAG wired to wrong pins); MCU drives TR SPI directly |
| Firmware | Shell + ARW helpers | Same direction; vendor **init table cleared** in this public tree |
| RF | 64-ch active board + passive companion boards | Exercised on bench VNA and a limited chamber set |

Details: [`docs/architecture.md`](docs/architecture.md), [`docs/bring-up-log.md`](docs/bring-up-log.md), [`cpld/README.md`](cpld/README.md).

## Repository layout

```text
firmware/stm32_arw_shell/   STM32 Core/ + User/ sources (.ioc, linker)
cpld/                       Verilog pass-through + testbench (historical)
tools/serial_config/        CLI helpers over the UART shell
tools/config_gui/           Small GUI to emit shell command patterns
docs/                       Architecture, bring-up, test methods, connector photos
measurements/               Note only — raw lab data not published
```

## Build notes (firmware)

1. Open `firmware/stm32_arw_shell/arw97521_g431.ioc` in STM32CubeMX / CubeIDE.
2. Generate or attach **STM32CubeG4 HAL/CMSIS** (`Drivers/` is not vendored here).
3. Add `User/Hal` and `User/Shell` to the build.
4. Fill the empty init table in `User/Hal/Src/arw97521.c` from your **licensed** vendor docs before depending on `arw init`.
5. Flash via SWD (connector callout: `docs/photos/J1_SWD.png`).

UART: USART1, **115200 8N1** (see `docs/photos/J2_USB_UART.png`).

## Host tools

```bash
cd tools/serial_config
python arw_serial_config.py --help
```

GUI helper: `tools/config_gui/arw_config_tool.py` (expects a local phase-weight spreadsheet you provide; not shipped).

Init sequences are **stripped** — see `tools/SANITIZATION.md`.

## Vendor / IP disclaimer

- ARW97521 is a third-party beamformer. This repo shares **our** board-control software structure and bring-up notes only.
- Do **not** treat omitted init tables as “defaults.” Using the chip still requires your own licensed documentation and compliance with the vendor’s terms.
- Schematic/PCB databases, BOM, fab packages, and raw lab archives are **not** included.
- Connector photos are pin-callout crops, not lab-interior documentation.

## License

No license file is included yet — ask the author before reusing.

## Author

Portfolio / lab verification work by [@yorushika086-gif](https://github.com/yorushika086-gif).
