// Instruction memory (I-space).  Byte-addressable read port.

module imem
  import babel_pkg::*;
#(
  parameter int DEPTH = IMEM_BYTES
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic [31:0]       addr,
  output logic [7:0]        rdata,
  input  logic              wr_en,
  input  logic [31:0]       wr_addr,
  input  logic [7:0]        wr_data
);

  logic [7:0] mem [0:DEPTH-1];

  integer i;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (i = 0; i < DEPTH; i++)
        mem[i] <= 8'h00;
    end else if (wr_en) begin
      if (wr_addr < DEPTH)
        mem[wr_addr] <= wr_data;
    end
  end

  always_comb begin
    if (addr < DEPTH)
      rdata = mem[addr];
    else
      rdata = 8'h00;
  end

endmodule
