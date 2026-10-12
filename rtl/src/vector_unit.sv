// Vector unit: sequential batch lookup / has-key over VBUF + table_rom.
// Processes `len` elements starting at vbuf address 0.
// For VLK: writes values to VBUF[0..len).
// For VHK: writes 0/1 hit flags to VBUF[0..len).

module vector_unit
  import babel_pkg::*;
#(
  parameter int W = DATA_W
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,
  input  logic              is_lookup,
  input  logic [15:0]       len,
  output logic              busy,
  output logic              done,
  output logic              v_we,
  output logic [$clog2(VBUF_ELEMS)-1:0] v_addr,
  output logic [W-1:0]      v_wdata,
  input  logic [W-1:0]      v_rdata,
  output logic [7:0]        t_key,
  input  logic [W-1:0]      t_value,
  input  logic              t_hit
);

  typedef enum logic [1:0] { IDLE, READ, WRITE, FINISH } st_e;
  st_e state;
  logic [15:0] idx;
  logic [W-1:0] key_hold;

  assign busy = (state != IDLE);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state    <= IDLE;
      idx      <= '0;
      done     <= 1'b0;
      v_we     <= 1'b0;
      v_addr   <= '0;
      v_wdata  <= '0;
      t_key    <= '0;
      key_hold <= '0;
    end else begin
      done  <= 1'b0;
      v_we  <= 1'b0;

      unique case (state)
        IDLE: begin
          if (start) begin
            idx   <= '0;
            state <= READ;
          end
        end

        READ: begin
          if (idx >= len) begin
            state <= FINISH;
          end else begin
            v_addr   <= idx[$clog2(VBUF_ELEMS)-1:0];
            key_hold <= v_rdata;
            t_key    <= v_rdata[7:0];
            state    <= WRITE;
          end
        end

        WRITE: begin
          v_addr  <= idx[$clog2(VBUF_ELEMS)-1:0];
          v_we    <= 1'b1;
          if (is_lookup)
            v_wdata <= t_hit ? t_value : '0;
          else
            v_wdata <= t_hit ? W'(1) : W'(0);
          idx   <= idx + 16'd1;
          state <= READ;
        end

        FINISH: begin
          done  <= 1'b1;
          state <= IDLE;
        end

        default: state <= IDLE;
      endcase
    end
  end

endmodule
