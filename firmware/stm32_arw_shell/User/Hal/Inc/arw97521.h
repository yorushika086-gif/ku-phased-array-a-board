/**
 * ARW97521 amplitude/phase helper and load timing (board firmware).
 *
 * Public tree note: proprietary vendor init sequences and datasheet AC
 * timing tables are omitted. Fill arw97521_init_table() entries from your
 * licensed documentation before production bring-up.
 *
 * This file does not depend on STM32 HAL. SPI frame packing is used by the
 * board layer in arw97521_board.c.
 */
#ifndef ARW97521_H
#define ARW97521_H

#include <stddef.h>
#include <stdint.h>

#define ARW97521_CA_MAX            31u
#define ARW97521_CHANNEL_COUNT     4u
#define ARW97521_BEAM_BYTES        16u
#define ARW97521_FRAME_DATA_MAX    18u

/* Register addresses used by this board's shell.
 * Confirm against your licensed datasheet before reuse elsewhere. */
#define ARW97521_REG_SPI_CTRL      0x000u
#define ARW97521_REG_TX_PHASE_CH1  0x001u
#define ARW97521_REG_TX_DSA_CH1    0x005u
#define ARW97521_REG_RX_PHASE_CH1  0x009u
#define ARW97521_REG_RX_DSA_CH1    0x00Du
#define ARW97521_REG_CH_ENABLE     0x011u
#define ARW97521_REG_ADC_CTRL      0x013u
#define ARW97521_REG_POWER         0x101u
#define ARW97521_REG_TEMP          0x102u

#define ARW97521_SPI_CTRL_ADDR_INC 0x20u
#define ARW97521_SPI_CTRL_RESET    0x80u
#define ARW97521_CH_ENABLE_ALL     0x0Fu

/** On this verification board, TR1..TR19 use SPI CA 0x00..0x12. */
#define ARW97521_BOARD_CA_FIRST    0x00u
#define ARW97521_BOARD_CA_LAST     0x12u

#define ARW97521_SPI_HZ            5312500u

/** Phase 6 bit, 5.625 deg/step. Attenuation bit weights: 0.5 dB .. 16 dB. */
#define ARW97521_PHASE_STEP_MDEG   5625
#define ARW97521_DSA_STEP_MDB      500
#define ARW97521_DSA_SPEC_MAX_MDB  23500
#define ARW97521_DSA_CODE_MAX_MDB  31500

#define ARW97521_LOAD_TX           1
#define ARW97521_LOAD_RX           2
#define ARW97521_LOAD_BOTH         3

typedef struct {
    uint16_t reg;
    uint8_t value;
} arw97521_reg_t;

typedef struct {
    uint8_t tx_phase[ARW97521_CHANNEL_COUNT];
    uint8_t tx_dsa[ARW97521_CHANNEL_COUNT];
    uint8_t rx_phase[ARW97521_CHANNEL_COUNT];
    uint8_t rx_dsa[ARW97521_CHANNEL_COUNT];
} arw97521_beam_t;

/**
 * Example from vendor docs: ADD pins 0x01 map to inverted CA 0x1E.
 * This board's `spi aw` / `arw wr` commands place the CA argument as-is.
 */
uint8_t arw97521_ca_from_add(uint8_t add_pins);

/**
 * Phase in millidegrees, folded to [0, 360000). 360 deg shares code with 0.
 * Attenuation in milli-dB. Returns 1 if above the 23.5 dB specified band,
 * -1 if out of encodeable range, 0 on success.
 */
int arw97521_phase_code(int32_t millidegree, uint8_t *code);
int arw97521_dsa_code(int32_t millidb, uint8_t *code);

/** Write frame: 2-byte header + data. rw=0. broadcast nonzero => BC=1, CA=0. */
size_t arw97521_pack_write(uint8_t ca, uint16_t reg, const uint8_t *data, size_t len,
                           int broadcast, uint8_t *out, size_t cap);

/** Read frame is a 2-byte header only (rw=1); host still clocks `len` data bytes. */
size_t arw97521_pack_read(uint8_t ca, uint16_t reg, uint8_t *out, size_t cap);

/** 16 bytes from TX phase base: TX ph x4, TX dsa x4, RX ph x4, RX dsa x4. */
size_t arw97521_pack_beam(const arw97521_beam_t *beam, uint8_t *out, size_t cap);

/** SPI_CTRL value used before a burst beam write (address auto-increment). */
uint8_t arw97521_increment_value(void);

/** Vendor init pairs — empty in the public tree until you fill them. */
const arw97521_reg_t *arw97521_init_table(size_t *count);

/**
 * CSB high: program latch. CSB low: ping-pong between two latched beams.
 * setup_ns / pulse_ns are board-side waits; this firmware uses 40 ns each.
 */
void arw97521_load_timing(int ping_pong, uint32_t *setup_ns, uint32_t *pulse_ns);

#endif
