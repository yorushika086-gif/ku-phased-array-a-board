#ifndef ARW97521_BOARD_H
#define ARW97521_BOARD_H

#include <stddef.h>
#include <stdint.h>

void arw97521_board_init(void);

int arw97521_spi_write(uint32_t addr, uint32_t reg, uint8_t *buf, uint32_t len);
int arw97521_spi_read(uint32_t addr, uint32_t reg, uint8_t *buf, uint32_t len);
int arw97521_spi_write_bc(uint32_t reg, uint8_t *buf, uint32_t len);

int arw97521_board_write(uint8_t ca, uint16_t reg, const uint8_t *data, size_t len, int broadcast);
int arw97521_board_read(uint8_t ca, uint16_t reg, uint8_t *value);
int arw97521_board_load(int target, int ping_pong);
int arw97521_board_set_tr(int tx_mode);
int arw97521_board_program_chips(void);
int arw97521_board_write_beam(uint8_t ca, const uint8_t raw[16]);
int arw97521_board_frame_start(uint32_t period_us, uint32_t tx_us, uint32_t rx_us, uint32_t count);
void arw97521_board_frame_stop(void);
void arw97521_frame_isr(void);

#endif
