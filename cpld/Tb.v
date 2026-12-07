// ============================================================================
//  tb_aboard_cpld —— 顶层透传 + 三态汇流验证（端口名对齐真实 .lpf）
//  假 MCU 主机(SPI Mode0, 24bit, MSB first) + 假 ARW97521 从机
//  判据：①SPI 透传逐位一致 ②控制线透传 ③MISO 无 X ④汇流返回正确 ⑤空闲 Hi-Z
//  跑法： iverilog -o tb top.v tb.v && vvp tb   然后  gtkwave dump.vcd
// ============================================================================
`timescale 1ns/1ps

module tb_aboard_cpld;

    localparam integer FRAME = 24;
    localparam         THALF = 50;      // SCLK 10MHz(仿真用)
    localparam         PREAMBLE_DC = 0; // 图3 vs 图4 前导位，TODO: confirm against datasheet figures；0/1 各跑对拍

    // ---- MCU 侧激励 ----
    reg  MCU_SPI_CLK, MCU_SPI_MOSI, MCU_SPI_CS;
    reg  MCU_GLOBAL_TR, MCU_TX_LOAD_EN, MCU_RX_LOAD_EN;
    wire MCU_SPI_MISO;

    // ---- TR 侧 ----
    wire SPI_CLK_1, SPI_MOSI_1, SPI_CS_1;
    wire GLOBAL_TR, TX_LOAD_EN, RX_LOAD_EN, PSM;
    wire SPI_MISO_1;

    integer errors = 0;

    // ---------------- DUT ----------------
    aboard_cpld_top u_dut (
        .MCU_SPI_CLK(MCU_SPI_CLK), .MCU_SPI_MOSI(MCU_SPI_MOSI),
        .MCU_SPI_MISO(MCU_SPI_MISO), .MCU_SPI_CS(MCU_SPI_CS),
        .MCU_GLOBAL_TR(MCU_GLOBAL_TR),
        .MCU_TX_LOAD_EN(MCU_TX_LOAD_EN), .MCU_RX_LOAD_EN(MCU_RX_LOAD_EN),
        .SPI_CLK_1(SPI_CLK_1), .SPI_MOSI_1(SPI_MOSI_1), .SPI_MISO_1(SPI_MISO_1),
        .SPI_CS_1(SPI_CS_1), .GLOBAL_TR(GLOBAL_TR),
        .TX_LOAD_EN(TX_LOAD_EN), .RX_LOAD_EN(RX_LOAD_EN), .PSM(PSM)
    );

    // ------------- 假 ARW97521 从机 -------------
    arw97521_bfm u_slave (
        .sclk(SPI_CLK_1), .mosi(SPI_MOSI_1), .cs_n(SPI_CS_1), .sdo(SPI_MISO_1)
    );

    // ------------- 假 MCU 主机：一次 SPI 收发 -------------
    task spi_xfer(input [FRAME-1:0] tx, output [FRAME-1:0] rx);
        integer i;
        begin
            MCU_SPI_CS   = 1'b0;
            MCU_SPI_MOSI = tx[FRAME-1];      // CPHA=0 首 bit 提前就位
            #(THALF);
            for (i = FRAME-1; i >= 0; i = i - 1) begin
                MCU_SPI_CLK = 1'b1;          // 上升沿采样
                rx[i]       = MCU_SPI_MISO;
                #(THALF);
                MCU_SPI_CLK = 1'b0;          // 下降沿移位
                if (i > 0) MCU_SPI_MOSI = tx[i-1];
                #(THALF);
            end
            MCU_SPI_CS   = 1'b1;
            MCU_SPI_MOSI = 1'b0;
            #(THALF);
        end
    endtask

    reg [FRAME-1:0] mosi_word, miso_word;

    initial begin
        $dumpfile("dump.vcd");
        $dumpvars(0, tb_aboard_cpld);

        MCU_SPI_CLK = 0; MCU_SPI_MOSI = 0; MCU_SPI_CS = 1;
        MCU_GLOBAL_TR = 0; MCU_TX_LOAD_EN = 0; MCU_RX_LOAD_EN = 0;
        #(4*THALF);

        // === 判据②：控制线透传（GLOBAL_TR / TX_LOAD_EN / RX_LOAD_EN）===
        MCU_GLOBAL_TR = 1; MCU_TX_LOAD_EN = 1; MCU_RX_LOAD_EN = 0; #(THALF);
        if (GLOBAL_TR===1'b1 && TX_LOAD_EN===1'b1 && RX_LOAD_EN===1'b0)
            $display("[PASS] 控制线透传  TR/TXL/RXL = %b%b%b",
                     GLOBAL_TR, TX_LOAD_EN, RX_LOAD_EN);
        else begin
            $display("[FAIL] 控制线透传异常"); errors = errors + 1;
        end
        MCU_GLOBAL_TR = 0; MCU_TX_LOAD_EN = 0; #(THALF);

        // === SPI 事务：发一帧，同时全双工读回从机预置值 ===
        mosi_word = 24'h12_34_56;
        spi_xfer(mosi_word, miso_word);
        #(2*THALF);

        // 判据①：SPI 透传逐位一致
        if (u_slave.rx_reg === mosi_word)
            $display("[PASS] SPI 透传   MCU->TR = %h", u_slave.rx_reg);
        else begin
            $display("[FAIL] SPI 透传错位  发=%h 收=%h", mosi_word, u_slave.rx_reg);
            errors = errors + 1;
        end

        // 判据③：返回路径无 X
        if (^miso_word === 1'bx) begin
            $display("[FAIL] MISO 出现 X/Z：%h", miso_word); errors = errors + 1;
        end else
            $display("[PASS] MISO 无 X   回读 = %h", miso_word);

        // 判据④：汇流返回正确
        if (miso_word === u_slave.TX_PATTERN)
            $display("[PASS] 三态汇流   TR->MCU = %h", miso_word);
        else begin
            $display("[FAIL] 汇流错误  期望=%h 实得=%h",
                     u_slave.TX_PATTERN, miso_word); errors = errors + 1;
        end

        // 判据⑤：空闲 MISO 高阻
        #(THALF);
        if (MCU_SPI_MISO === 1'bz)
            $display("[PASS] 空闲 MISO = Hi-Z");
        else begin
            $display("[FAIL] 空闲 MISO 未释放：%b", MCU_SPI_MISO); errors = errors + 1;
        end

        $display("[INFO] PSM 静态输出 = %b（CPLD 恒定，电平待 datasheet 定）", PSM);
        $display("---- 结束：%0d 个错误 ----", errors);
        $finish;
    end

endmodule


// ============================================================================
//  arw97521_bfm —— 假从机（行为级，全双工回环）
//  Mode0 / MSB first：CS 低沿装载，SCLK 上升沿采 MOSI，下降沿移出 SDO；
//  未选中 SDO=Hi-Z。够验 CPLD 透传+汇流；真芯片读时序/帧字段待细化。
// ============================================================================
module arw97521_bfm (
    input  wire sclk, input wire mosi, input wire cs_n, output wire sdo
);
    localparam integer FRAME = 24;
    localparam [FRAME-1:0] TX_PATTERN = 24'hA5_3C_69;

    reg [FRAME-1:0] tx_reg, rx_reg;
    reg             sdo_bit;
    integer         sidx;

    assign sdo = cs_n ? 1'bz : sdo_bit;

    always @(negedge cs_n) begin
        tx_reg = TX_PATTERN; rx_reg = {FRAME{1'b0}};
        sidx = FRAME-1; sdo_bit = tx_reg[FRAME-1];
    end
    always @(posedge sclk) if (!cs_n)
        rx_reg = {rx_reg[FRAME-2:0], mosi};
    always @(negedge sclk) if (!cs_n) begin
        sidx = sidx - 1;
        if (sidx >= 0) sdo_bit = tx_reg[sidx];
    end
endmodule