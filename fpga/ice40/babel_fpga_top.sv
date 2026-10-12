// iCEBreaker / iCE40-UP5K top-level for BabelForge.

module babel_fpga_top (
  input  logic clk_12m,
  input  logic btn_n,
  input  logic uart_rx,
  output logic uart_tx,
  output logic [2:0] led
);

  logic rst_n;
  assign rst_n = btn_n;

  logic [7:0] rx_data, tx_data;
  logic       rx_valid, tx_start, tx_busy;

  uart_rx #(.CLK_HZ(12_000_000), .BAUD(115_200)) u_rx (
    .clk(clk_12m), .rst_n(rst_n), .rx(uart_rx), .data(rx_data), .valid(rx_valid)
  );
  uart_tx #(.CLK_HZ(12_000_000), .BAUD(115_200)) u_tx (
    .clk(clk_12m), .rst_n(rst_n), .data(tx_data), .start(tx_start), .tx(uart_tx), .busy(tx_busy)
  );

  logic core_start, core_done, core_error;
  logic [31:0] core_result;
  logic imem_wr_en;
  logic [31:0] imem_wr_addr;
  logic [7:0] imem_wr_data;
  logic const_wr_en;
  logic [4:0] const_wr_idx;
  logic [31:0] const_wr_data;
  logic table_wr_en;
  logic [5:0] table_wr_idx;
  logic [7:0] table_wr_key;
  logic [31:0] table_wr_value;
  logic vbuf_wr_en;
  logic [9:0] vbuf_wr_addr;
  logic [31:0] vbuf_wr_data, vbuf_rd_data;
  logic [2:0] status_leds;
  assign led = status_leds;

  host_bridge u_bridge (
    .clk(clk_12m), .rst_n(rst_n),
    .rx_data(rx_data), .rx_valid(rx_valid),
    .tx_data(tx_data), .tx_start(tx_start), .tx_busy(tx_busy),
    .core_start(core_start), .core_done(core_done),
    .core_error(core_error), .core_result(core_result),
    .imem_wr_en(imem_wr_en), .imem_wr_addr(imem_wr_addr), .imem_wr_data(imem_wr_data),
    .const_wr_en(const_wr_en), .const_wr_idx(const_wr_idx), .const_wr_data(const_wr_data),
    .table_wr_en(table_wr_en), .table_wr_idx(table_wr_idx),
    .table_wr_key(table_wr_key), .table_wr_value(table_wr_value),
    .vbuf_wr_en(vbuf_wr_en), .vbuf_wr_addr(vbuf_wr_addr), .vbuf_wr_data(vbuf_wr_data),
    .status_leds(status_leds)
  );

  babel_core u_core (
    .clk(clk_12m), .rst_n(rst_n),
    .start(core_start), .done(core_done), .error(core_error), .result(core_result),
    .imem_wr_en(imem_wr_en), .imem_wr_addr(imem_wr_addr), .imem_wr_data(imem_wr_data),
    .const_wr_en(const_wr_en), .const_wr_idx(const_wr_idx), .const_wr_data(const_wr_data),
    .table_wr_en(table_wr_en), .table_wr_idx(table_wr_idx),
    .table_wr_key(table_wr_key), .table_wr_value(table_wr_value),
    .vbuf_wr_en(vbuf_wr_en), .vbuf_wr_addr(vbuf_wr_addr),
    .vbuf_wr_data(vbuf_wr_data), .vbuf_rd_data(vbuf_rd_data)
  );

endmodule
