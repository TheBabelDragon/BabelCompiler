// Domain table ROM (C-space).  Small combinational search.

module table_rom
  import babel_pkg::*;
#(
  parameter int ENTRIES = TABLE_ENTRIES,
  parameter int W       = DATA_W
) (
  input  logic                      clk,
  input  logic [7:0]                key,
  output logic [W-1:0]              value,
  output logic                      hit,
  input  logic                      wr_en,
  input  logic [$clog2(ENTRIES)-1:0] wr_idx,
  input  logic [7:0]                wr_key,
  input  logic [W-1:0]              wr_value
);

  logic [7:0]   keys  [0:ENTRIES-1];
  logic [W-1:0] vals  [0:ENTRIES-1];
  logic         valid [0:ENTRIES-1];

  integer i;
  always_ff @(posedge clk) begin
    if (wr_en) begin
      keys[wr_idx]  <= wr_key;
      vals[wr_idx]  <= wr_value;
      valid[wr_idx] <= 1'b1;
    end
  end

  always_comb begin
    hit   = 1'b0;
    value = '0;
    for (i = 0; i < ENTRIES; i++) begin
      if (valid[i] && keys[i] == key) begin
        hit   = 1'b1;
        value = vals[i];
      end
    end
  end

endmodule
