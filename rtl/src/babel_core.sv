// BabelForge core top — wires five memory spaces + decoder + stack + vector.

module babel_core
  import babel_pkg::*;
(
  input  logic          clk,
  input  logic          rst_n,
  input  logic          start,
  output logic          done,
  output logic          error,
  output logic [DATA_W-1:0] result,
  input  logic          imem_wr_en,
  input  logic [31:0]   imem_wr_addr,
  input  logic [7:0]    imem_wr_data,
  input  logic          const_wr_en,
  input  logic [4:0]    const_wr_idx,
  input  logic [DATA_W-1:0] const_wr_data,
  input  logic          table_wr_en,
  input  logic [$clog2(TABLE_ENTRIES)-1:0] table_wr_idx,
  input  logic [7:0]    table_wr_key,
  input  logic [DATA_W-1:0] table_wr_value,
  input  logic          vbuf_wr_en,
  input  logic [$clog2(VBUF_ELEMS)-1:0] vbuf_wr_addr,
  input  logic [DATA_W-1:0] vbuf_wr_data,
  output logic [DATA_W-1:0] vbuf_rd_data
);

  logic [DATA_W-1:0] const_pool [0:CONST_POOL-1];
  integer ci;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (ci = 0; ci < CONST_POOL; ci++)
        const_pool[ci] <= '0;
    end else if (const_wr_en) begin
      const_pool[const_wr_idx] <= const_wr_data;
    end
  end

  logic go, core_done, core_error;
  logic [DATA_W-1:0] core_result;

  host_if u_host (
    .clk(clk), .rst_n(rst_n),
    .start(start), .done(done), .error(error), .result(result),
    .core_done(core_done), .core_error(core_error), .core_result(core_result),
    .go(go)
  );

  logic [31:0] imem_addr;
  logic [7:0]  ib0, imem_rdata;

  imem u_imem (
    .clk(clk), .rst_n(rst_n),
    .addr(imem_addr), .rdata(imem_rdata),
    .wr_en(imem_wr_en), .wr_addr(imem_wr_addr), .wr_data(imem_wr_data)
  );

  assign ib0 = imem_rdata;

  logic sp_we;
  logic [$clog2(SCRATCH_WORDS)-1:0] sp_addr;
  logic [DATA_W-1:0] sp_wdata, sp_rdata;

  scratchpad u_sp (
    .clk(clk), .rst_n(rst_n),
    .we(sp_we), .addr(sp_addr), .wdata(sp_wdata), .rdata(sp_rdata)
  );

  logic [7:0] t_key;
  logic [DATA_W-1:0] t_value;
  logic t_hit;

  table_rom u_table (
    .clk(clk),
    .key(t_key), .value(t_value), .hit(t_hit),
    .wr_en(table_wr_en), .wr_idx(table_wr_idx),
    .wr_key(table_wr_key), .wr_value(table_wr_value)
  );

  logic v_we_core;
  logic [$clog2(VBUF_ELEMS)-1:0] v_addr_core;
  logic [DATA_W-1:0] v_wdata_core, v_rdata;

  logic v_we;
  logic [$clog2(VBUF_ELEMS)-1:0] v_addr;
  logic [DATA_W-1:0] v_wdata;
  assign v_we    = v_we_core | vbuf_wr_en;
  assign v_addr  = vbuf_wr_en ? vbuf_wr_addr : v_addr_core;
  assign v_wdata = vbuf_wr_en ? vbuf_wr_data : v_wdata_core;
  assign vbuf_rd_data = v_rdata;

  vbuf u_vbuf (
    .clk(clk), .rst_n(rst_n),
    .we(v_we), .addr(v_addr), .wdata(v_wdata), .rdata(v_rdata)
  );

  logic vec_start, vec_is_lookup, vec_done, vec_busy;
  logic [15:0] vec_len;

  vector_unit u_vec (
    .clk(clk), .rst_n(rst_n),
    .start(vec_start), .is_lookup(vec_is_lookup), .len(vec_len),
    .busy(vec_busy), .done(vec_done),
    .v_we(v_we_core), .v_addr(v_addr_core), .v_wdata(v_wdata_core), .v_rdata(v_rdata),
    .t_key(t_key), .t_value(t_value), .t_hit(t_hit)
  );

  stack_core u_core (
    .clk(clk), .rst_n(rst_n),
    .go(go), .done(core_done), .error(core_error), .result(core_result),
    .imem_addr(imem_addr),
    .imem_b0(ib0), .imem_b1(8'h00), .imem_b2(8'h00),
    .imem_b3(8'h00), .imem_b4(8'h00),
    .const_pool(const_pool),
    .sp_we(sp_we), .sp_addr(sp_addr), .sp_wdata(sp_wdata), .sp_rdata(sp_rdata),
    .vec_start(vec_start), .vec_is_lookup(vec_is_lookup), .vec_len(vec_len),
    .vec_done(vec_done), .vec_busy(vec_busy)
  );

endmodule
