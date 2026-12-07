// ============================================================================
//  aboard_cpld_top -- A-board CPLD top (LCMXO2-640HC / MachXO2)
//  Plan A: transparent buffer (no protocol conversion) + tri-state MISO merge.
//  Port names match aboard.lpf (15 nets, byte-for-byte).
//    Bank2(3.3V, LVCMOS33) = MCU side ; Bank3(2.5V, LVCMOS25) = TR side.
// ============================================================================
module aboard_cpld_top (
    // ---- MCU side (Bank2, 3.3V) ----
    input  wire MCU_SPI_CLK,
    input  wire MCU_SPI_MOSI,
    output wire MCU_SPI_MISO,    // CPLD tri-state-drives this back to MCU
    input  wire MCU_SPI_CS,
    input  wire MCU_GLOBAL_TR,
    input  wire MCU_TX_LOAD_EN,
    input  wire MCU_RX_LOAD_EN,

    // ---- TR side (Bank3, 2.5V) ----
    output wire SPI_CLK_1,
    output wire SPI_MOSI_1,
    input  wire SPI_MISO_1,      // TR chip SDO into CPLD (only group _1 for now)
    output wire SPI_CS_1,
    output wire GLOBAL_TR,
    output wire TX_LOAD_EN,
    output wire RX_LOAD_EN,
    output wire PSM              // CPLD static output, see bottom of file
);

    // ---- Plan A pass-through: MCU -> TR, all direct ----
    assign SPI_CLK_1  = MCU_SPI_CLK;
    assign SPI_MOSI_1 = MCU_SPI_MOSI;
    assign SPI_CS_1   = MCU_SPI_CS;
    assign GLOBAL_TR  = MCU_GLOBAL_TR;
    assign TX_LOAD_EN = MCU_TX_LOAD_EN;
    assign RX_LOAD_EN = MCU_RX_LOAD_EN;

    // ---- Tri-state MISO merge ----
    //  Drive TR's SDO back to MCU only while CS is low (read window),
    //  else Hi-Z so the CPLD does not hog the MCU MISO line.
    //  Single-group case could also be a plain buffer
    //  (assign MCU_SPI_MISO = SPI_MISO_1;), but the tri-state gate is kept
    //  as the merge point for future SPI_MISO_2 / _3 groups.
    assign MCU_SPI_MISO = (MCU_SPI_CS == 1'b0) ? SPI_MISO_1 : 1'bz;

    // ------------------------------------------------------------------------
    //  PSM: fixed as a CPLD static output. No MCU-side input; .lpf unchanged.
    //  One bit left to set -- check the ARW97521 datasheet PSM pin and set the
    //  constant below to the steady level for normal-operation / disable (0 or 1).
    // ------------------------------------------------------------------------
    localparam PSM_LEVEL = 1'b1;   // TODO: set to 0 or 1 per datasheet
    assign PSM = PSM_LEVEL;

endmodule