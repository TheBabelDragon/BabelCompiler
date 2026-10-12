// Simple UART TX — 8N1.

module uart_tx #(
  parameter int CLK_HZ = 12_000_000,
  parameter int BAUD   = 115_200
) (
  input  logic       clk,
  input  logic       rst_n,
  input  logic [7:0] data,
  input  logic       start,
  output logic       tx,
  output logic       busy
);

  localparam int DIV = CLK_HZ / BAUD;
  logic [$clog2(DIV)-1:0] div_cnt;
  logic baud_tick;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      div_cnt <= '0; baud_tick <= 1'b0;
    end else if (busy) begin
      if (div_cnt == DIV - 1) begin div_cnt <= '0; baud_tick <= 1'b1; end
      else begin div_cnt <= div_cnt + 1; baud_tick <= 1'b0; end
    end else begin
      div_cnt <= '0; baud_tick <= 1'b0;
    end
  end

  logic [3:0] bit_idx;
  logic [9:0] shift;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      tx <= 1'b1; busy <= 1'b0; bit_idx <= '0; shift <= '1;
    end else begin
      if (start && !busy) begin
        shift <= {1'b1, data, 1'b0}; busy <= 1'b1; bit_idx <= 4'd0; tx <= 1'b0;
      end else if (busy && baud_tick) begin
        tx <= shift[0]; shift <= {1'b1, shift[9:1]};
        if (bit_idx == 4'd9) busy <= 1'b0;
        else bit_idx <= bit_idx + 1;
      end
    end
  end

endmodule
