// Minimal simulation testbench for babel_core.
// Run: iverilog -g2012 -o sim rtl/src/*.sv rtl/tb/tb_babel_core.sv && vvp sim

`timescale 1ns/1ps

module tb_babel_core;
  import babel_pkg::*;

  logic clk, rst_n;
  logic start, done, error;
  logic [DATA_W-1:0] result;

  logic imem_wr_en;
  logic [31:0] imem_wr_addr;
  logic [7:0] imem_wr_data;

  logic const_wr_en;
  logic [4:0] const_wr_idx;
  logic [DATA_W-1:0] const_wr_data;

  logic table_wr_en;
  logic [$clog2(TABLE_ENTRIES)-1:0] table_wr_idx;
  logic [7:0] table_wr_key;
  logic [DATA_W-1:0] table_wr_value;

  logic vbuf_wr_en;
  logic [$clog2(VBUF_ELEMS)-1:0] vbuf_wr_addr;
  logic [DATA_W-1:0] vbuf_wr_data, vbuf_rd_data;

  babel_core dut (
    .clk(clk), .rst_n(rst_n),
    .start(start), .done(done), .error(error), .result(result),
    .imem_wr_en(imem_wr_en), .imem_wr_addr(imem_wr_addr), .imem_wr_data(imem_wr_data),
    .const_wr_en(const_wr_en), .const_wr_idx(const_wr_idx), .const_wr_data(const_wr_data),
    .table_wr_en(table_wr_en), .table_wr_idx(table_wr_idx),
    .table_wr_key(table_wr_key), .table_wr_value(table_wr_value),
    .vbuf_wr_en(vbuf_wr_en), .vbuf_wr_addr(vbuf_wr_addr),
    .vbuf_wr_data(vbuf_wr_data), .vbuf_rd_data(vbuf_rd_data)
  );

  initial clk = 0;
  always #5 clk = ~clk;

  task automatic load_const(input int idx, input [DATA_W-1:0] val);
    begin
      @(posedge clk);
      const_wr_en = 1; const_wr_idx = idx[4:0]; const_wr_data = val;
      @(posedge clk);
      const_wr_en = 0;
    end
  endtask

  task automatic load_table(input int idx, input [7:0] key, input [DATA_W-1:0] val);
    begin
      @(posedge clk);
      table_wr_en = 1; table_wr_idx = idx;
      table_wr_key = key; table_wr_value = val;
      @(posedge clk);
      table_wr_en = 0;
    end
  endtask

  integer errors;

  initial begin
    errors = 0;
    rst_n = 0; start = 0;
    imem_wr_en = 0; const_wr_en = 0; table_wr_en = 0; vbuf_wr_en = 0;
    repeat (4) @(posedge clk);
    rst_n = 1;
    repeat (2) @(posedge clk);

    load_const(0, 32'd3);
    load_const(1, 32'd4);
    $display("[TB] Const pool loaded: [0]=3 [1]=4");

    load_table(0, "A", 32'd10);
    load_table(1, "B", 32'd20);

    force dut.t_key = "A";
    #1;
    if (dut.t_hit !== 1'b1 || dut.t_value !== 32'd10) begin
      $display("[FAIL] table lookup A");
      errors++;
    end else
      $display("[PASS] table lookup A -> 10");

    force dut.t_key = "Z";
    #1;
    if (dut.t_hit !== 1'b0) begin
      $display("[FAIL] table lookup Z should miss");
      errors++;
    end else
      $display("[PASS] table lookup Z miss");

    release dut.t_key;

    if (errors == 0)
      $display("\n*** ALL TB CHECKS PASSED ***\n");
    else
      $display("\n*** %0d TB CHECKS FAILED ***\n", errors);

    $finish;
  end

endmodule
