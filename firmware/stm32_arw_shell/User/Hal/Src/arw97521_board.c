#include "../Inc/arw97521_board.h"
#include "../Inc/arw97521.h"
#include "main.h"

extern SPI_HandleTypeDef hspi1;
extern TIM_HandleTypeDef htim2;

enum {
    FRAME_TX = 0,
    FRAME_RX = 1,
    FRAME_GAP = 2
};

static volatile uint8_t g_frame_run;
static volatile uint8_t g_frame_state;
static volatile uint32_t g_tx_us;
static volatile uint32_t g_rx_us;
static volatile uint32_t g_gap_us;
static volatile uint32_t g_left;

static void delay_ns(uint32_t ns)
{
    uint32_t cycles;
    uint32_t start;

    cycles = (uint32_t)(((uint64_t)SystemCoreClock * ns + 999999999ull) / 1000000000ull);
    if (cycles < 2u) {
        cycles = 2u;
    }
    start = DWT->CYCCNT;
    while ((DWT->CYCCNT - start) < cycles) {
        __NOP();
    }
}

static int spi_send(const uint8_t *tx, uint8_t *rx, uint16_t len)
{
    HAL_StatusTypeDef status;

    HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_RESET);
    if (rx == 0) {
        status = HAL_SPI_Transmit(&hspi1, (uint8_t *)tx, len, 100);
    } else {
        status = HAL_SPI_TransmitReceive(&hspi1, (uint8_t *)tx, rx, len, 100);
    }
    HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
    return (status == HAL_OK) ? 0 : -1;
}

static void pulse(uint16_t pin)
{
    HAL_GPIO_WritePin(GPIOB, pin, GPIO_PIN_SET);
    delay_ns(40);
    HAL_GPIO_WritePin(GPIOB, pin, GPIO_PIN_RESET);
    delay_ns(20);
}

void arw97521_board_init(void)
{
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
    HAL_GPIO_WritePin(MCU_TX_LOAD_EN_GPIO_Port, MCU_TX_LOAD_EN_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(MCU_RX_LOAD_EN_GPIO_Port, MCU_RX_LOAD_EN_Pin, GPIO_PIN_RESET);
}

int arw97521_board_write(uint8_t ca, uint16_t reg, const uint8_t *data, size_t len, int broadcast)
{
    uint8_t frame[2u + ARW97521_FRAME_DATA_MAX];
    size_t size;

    size = arw97521_pack_write(ca, reg, data, len, broadcast, frame, sizeof(frame));
    if (size == 0u || size > 0xFFFFu) {
        return -1;
    }
    return spi_send(frame, 0, (uint16_t)size);
}

int arw97521_board_read(uint8_t ca, uint16_t reg, uint8_t *value)
{
    uint8_t tx[3] = {0xFF, 0xFF, 0xFF};
    uint8_t rx[3] = {0};
    size_t size;

    if (value == 0) {
        return -1;
    }
    size = arw97521_pack_read(ca, reg, tx, sizeof(tx));
    if (size != 2u) {
        return -1;
    }
    if (spi_send(tx, rx, 3) != 0) {
        return -1;
    }
    *value = rx[2];
    return 0;
}

int arw97521_spi_write(uint32_t addr, uint32_t reg, uint8_t *buf, uint32_t len)
{
    if (buf == 0 || len == 0u) {
        return -1;
    }
    return arw97521_board_write((uint8_t)addr, (uint16_t)reg, buf, len, 0);
}

int arw97521_spi_write_bc(uint32_t reg, uint8_t *buf, uint32_t len)
{
    if (buf == 0 || len == 0u) {
        return -1;
    }
    return arw97521_board_write(0, (uint16_t)reg, buf, len, 1);
}

int arw97521_spi_read(uint32_t addr, uint32_t reg, uint8_t *buf, uint32_t len)
{
    uint32_t i;

    if (buf == 0 || len == 0u || len > 8u) {
        return -1;
    }
    for (i = 0; i < len; ++i) {
        if (arw97521_board_read((uint8_t)addr, (uint16_t)(reg + i), &buf[i]) != 0) {
            return -1;
        }
    }
    return 0;
}

int arw97521_board_load(int target, int ping_pong)
{
    if (target != ARW97521_LOAD_TX && target != ARW97521_LOAD_RX && target != ARW97521_LOAD_BOTH) {
        return -1;
    }
    if (ping_pong) {
        HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_RESET);
    } else {
        HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
    }
    delay_ns(40);
    if ((target & ARW97521_LOAD_TX) != 0) {
        pulse(MCU_TX_LOAD_EN_Pin);
    }
    if ((target & ARW97521_LOAD_RX) != 0) {
        pulse(MCU_RX_LOAD_EN_Pin);
    }
    HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
    return 0;
}

int arw97521_board_set_tr(int tx_mode)
{
    HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin,
                      tx_mode ? GPIO_PIN_SET : GPIO_PIN_RESET);
    return 0;
}

int arw97521_board_program_chips(void)
{
    const arw97521_reg_t *table;
    size_t count;
    size_t i;
    uint8_t reset = ARW97521_SPI_CTRL_RESET;

    HAL_Delay(1);
    if (arw97521_board_write(0, ARW97521_REG_SPI_CTRL, &reset, 1, 1) != 0) {
        return -1;
    }
    if (arw97521_board_load(ARW97521_LOAD_BOTH, 0) != 0) {
        return -1;
    }
    table = arw97521_init_table(&count);
    for (i = 0; i < count; ++i) {
        if (arw97521_board_write(0, table[i].reg, &table[i].value, 1, 1) != 0) {
            return -1;
        }
    }
    return 0;
}

int arw97521_board_write_beam(uint8_t ca, const uint8_t raw[16])
{
    uint8_t inc = arw97521_increment_value();

    if (raw == 0) {
        return -1;
    }
    if (arw97521_board_write(ca, ARW97521_REG_SPI_CTRL, &inc, 1, 0) != 0) {
        return -1;
    }
    return arw97521_board_write(ca, ARW97521_REG_TX_PHASE_CH1, raw, ARW97521_BEAM_BYTES, 0);
}

static void frame_advance(uint32_t next_us, uint8_t next_state)
{
    __HAL_TIM_SET_AUTORELOAD(&htim2, next_us - 1u);
    __HAL_TIM_SET_COUNTER(&htim2, 0);
    g_frame_state = next_state;
}

static void frame_period_done(void)
{
    if (g_left != 0xFFFFFFFFu) {
        g_left--;
        if (g_left == 0u) {
            g_frame_run = 0;
            HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin, GPIO_PIN_RESET);
            __HAL_TIM_DISABLE_IT(&htim2, TIM_IT_UPDATE);
            __HAL_TIM_DISABLE(&htim2);
            return;
        }
    }
    HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin, GPIO_PIN_SET);
    frame_advance(g_tx_us, FRAME_TX);
}

void arw97521_frame_isr(void)
{
    if (!g_frame_run) {
        return;
    }
    if (g_frame_state == FRAME_TX) {
        HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin, GPIO_PIN_RESET);
        if (g_rx_us != 0u) {
            frame_advance(g_rx_us, FRAME_RX);
        } else if (g_gap_us != 0u) {
            frame_advance(g_gap_us, FRAME_GAP);
        } else {
            frame_period_done();
        }
    } else if (g_frame_state == FRAME_RX) {
        if (g_gap_us != 0u) {
            frame_advance(g_gap_us, FRAME_GAP);
        } else {
            frame_period_done();
        }
    } else {
        frame_period_done();
    }
}

int arw97521_board_frame_start(uint32_t period_us, uint32_t tx_us, uint32_t rx_us, uint32_t count)
{
    uint32_t gap;

    if (tx_us == 0u || period_us < tx_us || (period_us - tx_us) < rx_us) {
        return -1;
    }
    gap = period_us - tx_us - rx_us;
    arw97521_board_frame_stop();

    g_tx_us = tx_us;
    g_rx_us = rx_us;
    g_gap_us = gap;
    g_left = (count == 0u) ? 0xFFFFFFFFu : count;
    g_frame_state = FRAME_TX;

    htim2.Init.Prescaler = 169;
    htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
    htim2.Init.Period = tx_us - 1u;
    htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
    htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;
    if (HAL_TIM_Base_Init(&htim2) != HAL_OK) {
        return -1;
    }
    __HAL_TIM_SET_COUNTER(&htim2, 0);
    __HAL_TIM_CLEAR_FLAG(&htim2, TIM_FLAG_UPDATE);
    HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin, GPIO_PIN_SET);
    g_frame_run = 1;
    if (HAL_TIM_Base_Start_IT(&htim2) != HAL_OK) {
        g_frame_run = 0;
        return -1;
    }
    return 0;
}

void arw97521_board_frame_stop(void)
{
    g_frame_run = 0;
    HAL_TIM_Base_Stop_IT(&htim2);
    HAL_GPIO_WritePin(MCU_GLOBAL_TR_GPIO_Port, MCU_GLOBAL_TR_Pin, GPIO_PIN_RESET);
}
