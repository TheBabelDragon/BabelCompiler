// SHA-256 unit stub (Sprint 10) — structural placeholder, NOT crypto-correct.
// Wire into stack_core later; full 64-round pipeline is a follow-on task.

module sha256_unit (
  input  logic         clk,
  input  logic         rst_n,
  input  logic         start,
  input  logic [7:0]   byte_in,
  input  logic         byte_valid,
  input  logic         byte_last,
  output logic         busy,
  output logic         done,
  output logic [255:0] digest
);

  localparam logic [31:0] H0_IV = 32'h6a09e667;
  localparam logic [31:0] H1_IV = 32'hbb67ae85;

  typedef enum logic [1:0] { IDLE, LOAD, PAD, FINISH } st_e;
  st_e state;
  logic [31:0] bitlen;
  logic [5:0]  idx;

  assign busy = (state != IDLE && state != FINISH);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE; done <= 1'b0; digest <= '0; bitlen <= '0; idx <= '0;
    end else begin
      done <= 1'b0;
      unique case (state)
        IDLE: if (start) begin idx <= '0; bitlen <= '0; state <= LOAD; end
        LOAD: if (byte_valid) begin
          bitlen <= bitlen + 32'd8;
          idx <= idx + 6'd1;
          if (byte_last) state <= PAD;
        end
        PAD: state <= FINISH;
        FINISH: begin
          digest <= {H0_IV ^ bitlen, H1_IV, 192'b0};
          done <= 1'b1;
          state <= IDLE;
        end
        default: state <= IDLE;
      endcase
    end
  end

endmodule
