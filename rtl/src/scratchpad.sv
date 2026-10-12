// Scalar scratchpad (S-space): locals + operand stack.

module scratchpad
  import babel_pkg::*;
#(
  parameter int DEPTH = SCRATCH_WORDS,
  parameter int W     = DATA_W
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              we,
  input  logic [$clog2(DEPTH)-1:0] addr,
  input  logic [W-1:0]      wdata,
  output logic [W-1:0]      rdata
);

  logic [W-1:0] mem [0:DEPTH-1];

  integer i;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (i = 0; i < DEPTH; i++)
        mem[i] <= '0;
    end else if (we) begin
      mem[addr] <= wdata;
    end
  end

  assign rdata = mem[addr];

endmodule
