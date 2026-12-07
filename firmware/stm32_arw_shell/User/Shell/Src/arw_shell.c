#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../Inc/arw_shell.h"
#include "../Inc/commands.h"
#include "../../Hal/Inc/arw97521.h"
#include "../../Hal/Inc/arw97521_board.h"

static int32_t milli_of(float value)
{
    if (value >= 0.0f) {
        return (int32_t)(value * 1000.0f + 0.5f);
    }
    return (int32_t)(value * 1000.0f - 0.5f);
}

static int parse_ca(const char *text, uint8_t *ca)
{
    unsigned long value = strtoul(text, 0, 0);
    if (value > ARW97521_CA_MAX) {
        return -1;
    }
    *ca = (uint8_t)value;
    return 0;
}

static int parse_channel(const char *text, uint8_t *channel)
{
    unsigned long value = strtoul(text, 0, 10);
    if (value < 1u || value > 4u) {
        return -1;
    }
    *channel = (uint8_t)value;
    return 0;
}

static int parse_side(const char *text, int *rx)
{
    if (strcmp(text, "tx") == 0) {
        *rx = 0;
        return 0;
    }
    if (strcmp(text, "rx") == 0) {
        *rx = 1;
        return 0;
    }
    return -1;
}

static int parse_target(const char *text)
{
    if (strcmp(text, "tx") == 0) {
        return ARW97521_LOAD_TX;
    }
    if (strcmp(text, "rx") == 0) {
        return ARW97521_LOAD_RX;
    }
    if (strcmp(text, "both") == 0) {
        return ARW97521_LOAD_BOTH;
    }
    return -1;
}

static void print_usage(void)
{
    printf("arw init\r\n");
    printf("arw phase <ca> <ch> <tx|rx> <deg>\r\n");
    printf("arw dsa <ca> <ch> <tx|rx> <dB>\r\n");
    printf("arw beam <ca> <tx phase x4> <tx dB x4> <rx phase x4> <rx dB x4>\r\n");
    printf("arw latch <tx|rx|both>\r\n");
    printf("arw ping <tx|rx|both>\r\n");
    printf("arw tr <tx|rx>\r\n");
    printf("arw frame <period_us> <tx_us> <rx_us> [count]\r\n");
    printf("arw frame stop\r\n");
    printf("arw wr <ca> <reg> <value>\r\n");
    printf("arw rd <ca> <reg>\r\n");
    printf("ca is the SPI CA field, TR1..TR19 = 0..0x12. latch/ping apply to every chip.\r\n");
    printf("phase step 5.625 deg, atten step 0.5 dB. Writes stay shadowed until latch.\r\n");
}

static int warn_dsa(int status, float db)
{
    if (status < 0) {
        printf("atten out of range: %.3f dB\r\n", db);
        return -1;
    }
    if (status > 0) {
        printf("note: %.3f dB is above the 23.5 dB specified range\r\n", db);
    }
    return 0;
}

static int cmd_phase(int argc, char *argv[])
{
    uint8_t ca;
    uint8_t channel;
    uint8_t code;
    int rx;
    int status;
    uint16_t reg;
    float degree;

    if (argc != 6 || parse_ca(argv[2], &ca) != 0 || parse_channel(argv[3], &channel) != 0 ||
        parse_side(argv[4], &rx) != 0) {
        return CMDLINE_INVALIA_ARGS;
    }
    degree = strtof(argv[5], 0);
    status = arw97521_phase_code(milli_of(degree), &code);
    if (status != 0) {
        return CMDLINE_RUN_FAIL;
    }
    reg = (uint16_t)((rx ? ARW97521_REG_RX_PHASE_CH1 : ARW97521_REG_TX_PHASE_CH1) + channel - 1u);
    if (arw97521_board_write(ca, reg, &code, 1, 0) != 0) {
        return CMDLINE_RUN_FAIL;
    }
    printf("CA 0x%02X %s CH%u phase code 0x%02X\r\n", ca, rx ? "RX" : "TX", channel, code);
    return 0;
}

static int cmd_dsa(int argc, char *argv[])
{
    uint8_t ca;
    uint8_t channel;
    uint8_t code;
    int rx;
    int status;
    uint16_t reg;
    float db;

    if (argc != 6 || parse_ca(argv[2], &ca) != 0 || parse_channel(argv[3], &channel) != 0 ||
        parse_side(argv[4], &rx) != 0) {
        return CMDLINE_INVALIA_ARGS;
    }
    db = strtof(argv[5], 0);
    status = arw97521_dsa_code(milli_of(db), &code);
    if (warn_dsa(status, db) != 0) {
        return CMDLINE_RUN_FAIL;
    }
    reg = (uint16_t)((rx ? ARW97521_REG_RX_DSA_CH1 : ARW97521_REG_TX_DSA_CH1) + channel - 1u);
    if (arw97521_board_write(ca, reg, &code, 1, 0) != 0) {
        return CMDLINE_RUN_FAIL;
    }
    printf("CA 0x%02X %s CH%u atten code 0x%02X\r\n", ca, rx ? "RX" : "TX", channel, code);
    return 0;
}

static int cmd_beam(int argc, char *argv[])
{
    arw97521_beam_t beam;
    uint8_t ca;
    uint8_t raw[ARW97521_BEAM_BYTES];
    int i;
    int status;

    if (argc != 19 || parse_ca(argv[2], &ca) != 0) {
        return CMDLINE_INVALIA_ARGS;
    }
    for (i = 0; i < 4; ++i) {
        status = arw97521_phase_code(milli_of(strtof(argv[3 + i], 0)), &beam.tx_phase[i]);
        if (status != 0) {
            return CMDLINE_RUN_FAIL;
        }
        status = arw97521_dsa_code(milli_of(strtof(argv[7 + i], 0)), &beam.tx_dsa[i]);
        if (warn_dsa(status, strtof(argv[7 + i], 0)) != 0) {
            return CMDLINE_RUN_FAIL;
        }
        status = arw97521_phase_code(milli_of(strtof(argv[11 + i], 0)), &beam.rx_phase[i]);
        if (status != 0) {
            return CMDLINE_RUN_FAIL;
        }
        status = arw97521_dsa_code(milli_of(strtof(argv[15 + i], 0)), &beam.rx_dsa[i]);
        if (warn_dsa(status, strtof(argv[15 + i], 0)) != 0) {
            return CMDLINE_RUN_FAIL;
        }
    }
    if (arw97521_pack_beam(&beam, raw, sizeof(raw)) != ARW97521_BEAM_BYTES) {
        return CMDLINE_RUN_FAIL;
    }
    if (arw97521_board_write_beam(ca, raw) != 0) {
        return CMDLINE_RUN_FAIL;
    }
    printf("CA 0x%02X beam shadow written, run arw latch to apply\r\n", ca);
    return 0;
}

int Cmd_arw(int argc, char *argv[])
{
    uint8_t ca;
    uint8_t value;
    unsigned long reg;
    int target;

    if (argc < 2 || strcmp(argv[1], "help") == 0 || strcmp(argv[1], "?") == 0) {
        print_usage();
        return 0;
    }
    if (strcmp(argv[1], "init") == 0 && argc == 2) {
        if (arw97521_board_program_chips() != 0) {
            return CMDLINE_RUN_FAIL;
        }
        printf("broadcast init done\r\n");
        return 0;
    }
    if (strcmp(argv[1], "phase") == 0) {
        return cmd_phase(argc, argv);
    }
    if (strcmp(argv[1], "dsa") == 0) {
        return cmd_dsa(argc, argv);
    }
    if (strcmp(argv[1], "beam") == 0) {
        return cmd_beam(argc, argv);
    }
    if (strcmp(argv[1], "latch") == 0 && argc == 3) {
        target = parse_target(argv[2]);
        if (target < 0 || arw97521_board_load(target, 0) != 0) {
            return CMDLINE_INVALIA_ARGS;
        }
        printf("latched\r\n");
        return 0;
    }
    if (strcmp(argv[1], "ping") == 0 && argc == 3) {
        target = parse_target(argv[2]);
        if (target < 0 || arw97521_board_load(target, 1) != 0) {
            return CMDLINE_INVALIA_ARGS;
        }
        printf("ping-pong\r\n");
        return 0;
    }
    if (strcmp(argv[1], "tr") == 0 && argc == 3) {
        if (strcmp(argv[2], "tx") != 0 && strcmp(argv[2], "rx") != 0) {
            return CMDLINE_INVALIA_ARGS;
        }
        arw97521_board_frame_stop();
        arw97521_board_set_tr(strcmp(argv[2], "tx") == 0);
        printf("T/R = %s\r\n", argv[2]);
        return 0;
    }
    if (strcmp(argv[1], "frame") == 0 && argc == 3 && strcmp(argv[2], "stop") == 0) {
        arw97521_board_frame_stop();
        printf("frame stopped\r\n");
        return 0;
    }
    if (strcmp(argv[1], "frame") == 0 && (argc == 5 || argc == 6)) {
        uint32_t period = strtoul(argv[2], 0, 10);
        uint32_t tx = strtoul(argv[3], 0, 10);
        uint32_t rx = strtoul(argv[4], 0, 10);
        uint32_t count = (argc == 6) ? strtoul(argv[5], 0, 10) : 0u;
        if (arw97521_board_frame_start(period, tx, rx, count) != 0) {
            return CMDLINE_INVALIA_ARGS;
        }
        printf("frame %lu us, TX %lu us, RX %lu us, count %lu\r\n",
               (unsigned long)period, (unsigned long)tx, (unsigned long)rx, (unsigned long)count);
        return 0;
    }
    if (strcmp(argv[1], "wr") == 0 && argc == 5) {
        reg = strtoul(argv[3], 0, 0);
        value = (uint8_t)strtoul(argv[4], 0, 0);
        if (parse_ca(argv[2], &ca) != 0 || reg > 0x1FFul) {
            return CMDLINE_INVALIA_ARGS;
        }
        if (arw97521_board_write(ca, (uint16_t)reg, &value, 1, 0) != 0) {
            return CMDLINE_RUN_FAIL;
        }
        printf("wrote CA 0x%02X reg 0x%03lX = 0x%02X\r\n", ca, reg, value);
        return 0;
    }
    if (strcmp(argv[1], "rd") == 0 && argc == 4) {
        reg = strtoul(argv[3], 0, 0);
        if (parse_ca(argv[2], &ca) != 0 || reg > 0x1FFul) {
            return CMDLINE_INVALIA_ARGS;
        }
        if (arw97521_board_read(ca, (uint16_t)reg, &value) != 0) {
            return CMDLINE_RUN_FAIL;
        }
        printf("CA 0x%02X reg 0x%03lX = 0x%02X\r\n", ca, reg, value);
        return 0;
    }
    print_usage();
    return CMDLINE_INVALIA_ARGS;
}
