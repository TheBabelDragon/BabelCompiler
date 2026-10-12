// Simple UART RX — 8N1, oversampled 16×.

module uart_rx #(
  parameter int CLK_HZ = 12_000_000,
  parameter int BAUD   = 115_200
) (
  input  logic       clk,
  input  logic       rst_n,
  input  logic       rx,
  output logic [7:0] data,
  output logic       valid
);

  localparam int DIV = CLK_HZ / (BAUD * 16);
  logic [$clog2(DIV)-1:0] div_cnt;
  logic tick;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      div_cnt <= '0;
      tick    <= 1'b0;
    end else begin
      if (div_cnt == DIV - 1) begin
        div_cnt <= '0;
        tick    <= 1'b1;
      end else begin
        div_cnt <= div_cnt + 1;
        tick    <= 1'b0;
      end
    end
  end

  typedef enum logic [1:0] { IDLE, START, DATA, STOP } st_e;
  st_e state;
  logic [3:0] os_cnt;
  logic [2:0] bit_idx;
  logic [7:0] shift;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state   <= IDLE;
      valid   <= 1'b0;
      data    <= '0;
      os_cnt  <= '0;
      bit_idx <= '0;
      shift   <= '0;
    end else begin
      valid <= 1'b0;
      if (tick) begin
        unique case (state)
          IDLE: if (!rx) begin state <= START; os_cnt <= 4'd0; end
          START: begin
            if (os_cnt == 4'd7) begin
              if (!rx) begin state <= DATA; os_cnt <= 4'd0; bit_idx <= 3'd0; end
              else state <= IDLE;
            end else os_cnt <= os_cnt + 1;
          end
          DATA: begin
            if (os_cnt == 4'd15) begin
              shift[bit_idx] <= rx;
              os_cnt <= 4'd0;
              if (bit_idx == 3'd7) state <= STOP;
              else bit_idx <= bit_idx + 1;
            end else os_cnt <= os_cnt + 1;
          end
          STOP: begin
            if (os_cnt == 4'd15) begin data <= shift; valid <= 1'b1; state <= IDLE; end
            else os_cnt <= os_cnt + 1;
          end
          default: state <= IDLE;
        endcase
      end
    end
  end

endmodule
