// Host I/O (H-space): doorbell + result register.

module host_if
  import babel_pkg::*;
#(
  parameter int W = DATA_W
) (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          start,
  output logic          done,
  output logic          error,
  output logic [W-1:0]  result,
  input  logic          core_done,
  input  logic          core_error,
  input  logic [W-1:0]  core_result,
  output logic          go
);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      go     <= 1'b0;
      done   <= 1'b0;
      error  <= 1'b0;
      result <= '0;
    end else begin
      if (start)
        go <= 1'b1;
      if (core_done || core_error)
        go <= 1'b0;

      if (core_done) begin
        done   <= 1'b1;
        error  <= 1'b0;
        result <= core_result;
      end else if (core_error) begin
        done   <= 1'b1;
        error  <= 1'b1;
      end else if (start) begin
        done  <= 1'b0;
        error <= 1'b0;
      end
    end
  end

endmodule
