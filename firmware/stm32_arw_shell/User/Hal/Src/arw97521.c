#include "../Inc/arw97521.h"

uint8_t arw97521_ca_from_add(uint8_t add_pins)
{
    return (uint8_t)((~add_pins) & 0x1Fu);
}

int arw97521_phase_code(int32_t millidegree, uint8_t *code)
{
    int32_t norm;
    int32_t value;

    if (code == 0) {
        return -1;
    }
    norm = millidegree % 360000;
    if (norm < 0) {
        norm += 360000;
    }
    value = (norm + (ARW97521_PHASE_STEP_MDEG / 2)) / ARW97521_PHASE_STEP_MDEG;
    if (value >= 64) {
        value = 0;
    }
    *code = (uint8_t)value;
    return 0;
}

int arw97521_dsa_code(int32_t millidb, uint8_t *code)
{
    int32_t value;

    if (code == 0 || millidb < 0 || millidb > ARW97521_DSA_CODE_MAX_MDB) {
        return -1;
    }
    value = (millidb + (ARW97521_DSA_STEP_MDB / 2)) / ARW97521_DSA_STEP_MDB;
    if (value > 63) {
        return -1;
    }
    *code = (uint8_t)value;
    if (millidb > ARW97521_DSA_SPEC_MAX_MDB) {
        return 1;
    }
    return 0;
}

static size_t pack_header(uint8_t ca, uint16_t reg, int is_read, int broadcast,
                           uint8_t *out, size_t cap)
{
    uint16_t header;

    if (out == 0 || cap < 2u || reg > 0x1FFu || ca > ARW97521_CA_MAX) {
        return 0;
    }
    header = (uint16_t)(reg & 0x1FFu);
    if (!broadcast) {
        header |= (uint16_t)((ca & 0x1Fu) << 9);
    }
    if (broadcast) {
        header |= (uint16_t)(1u << 14);
    }
    if (is_read) {
        header |= (uint16_t)(1u << 15);
    }
    out[0] = (uint8_t)(header >> 8);
    out[1] = (uint8_t)(header & 0xFFu);
    return 2u;
}

size_t arw97521_pack_write(uint8_t ca, uint16_t reg, const uint8_t *data, size_t len,
                           int broadcast, uint8_t *out, size_t cap)
{
    size_t i;

    if (len > ARW97521_FRAME_DATA_MAX || (len > 0 && data == 0)) {
        return 0;
    }
    if (pack_header(ca, reg, 0, broadcast, out, cap) != 2u || cap < len + 2u) {
        return 0;
    }
    for (i = 0; i < len; ++i) {
        out[2u + i] = data[i];
    }
    return len + 2u;
}

size_t arw97521_pack_read(uint8_t ca, uint16_t reg, uint8_t *out, size_t cap)
{
    return pack_header(ca, reg, 1, 0, out, cap);
}

size_t arw97521_pack_beam(const arw97521_beam_t *beam, uint8_t *out, size_t cap)
{
    uint8_t i;

    if (beam == 0 || out == 0 || cap < ARW97521_BEAM_BYTES) {
        return 0;
    }
    for (i = 0; i < ARW97521_CHANNEL_COUNT; ++i) {
        if ((beam->tx_phase[i] | beam->tx_dsa[i] | beam->rx_phase[i] | beam->rx_dsa[i]) > 0x3Fu) {
            return 0;
        }
        out[i] = beam->tx_phase[i];
        out[4u + i] = beam->tx_dsa[i];
        out[8u + i] = beam->rx_phase[i];
        out[12u + i] = beam->rx_dsa[i];
    }
    return ARW97521_BEAM_BYTES;
}

uint8_t arw97521_increment_value(void)
{
    return ARW97521_SPI_CTRL_ADDR_INC;
}

/*
 * Vendor chip bring-up sequence omitted from this public tree.
 * Copy the register/value pairs from your licensed datasheet / FAE init
 * note into this array before calling arw97521_board_program_chips().
 */
/* Placeholder so the translation unit stays valid with an empty table. */
static const arw97521_reg_t arw97521_init_table_data[1] = {
    {0x000u, 0x00u} /* replace entire table from your licensed init note */
};

const arw97521_reg_t *arw97521_init_table(size_t *count)
{
    if (count != 0) {
        /* Public tree ships with count 0 until you paste real pairs. */
        *count = 0;
    }
    return arw97521_init_table_data;
}

void arw97521_load_timing(int ping_pong, uint32_t *setup_ns, uint32_t *pulse_ns)
{
    (void)ping_pong;
    if (setup_ns != 0) {
        *setup_ns = 40u;
    }
    if (pulse_ns != 0) {
        *pulse_ns = 40u;
    }
}
