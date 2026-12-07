# STM32G431 firmware (`arw97521_g431`)

Application sources from the verification-board bring-up tree:

- `Core/` — Cube-generated startup, FreeRTOS hook, IRQ, MSP
- `User/Hal/` — ARW97521 frame packing + board SPI/GPIO/TIM helpers
- `User/Shell/` — UART command shell (`arw`, `spi`, `gpio`, …)
- `arw97521_g431.ioc` — CubeMX pin/clock configuration
- `STM32G431CBTX_FLASH.ld` — linker script

## Not included (on purpose)

ST `Drivers/` (CMSIS + HAL) and Eclipse `.metadata` / `Debug/` objects are omitted.
Regenerate or copy HAL from STM32CubeFW_G4 / CubeIDE using the `.ioc`, then add this `User/` tree to the project.

## Sanitization

Vendor chip **init register sequences** were cleared from `arw97521.c`.
`arw97521_init_table()` returns count `0` until you paste pairs from your licensed docs.
See `../../tools/SANITIZATION.md`.

## Serial shell (USART1, 115200 8N1)

After `arw97521_board_init()`, the shell exposes commands such as:

- `arw init` — runs soft-reset + init table (no-op table in public tree)
- `arw phase` / `arw dsa` / `arw beam`
- `arw latch` / `arw ping` / `arw tr` / `arw frame`
- `arw wr` / `arw rd`

Exact help text is printed by the firmware at runtime.
