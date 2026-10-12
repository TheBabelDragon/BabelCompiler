// UART host bridge — command parser for babel_core load/run ports.

module host_bridge
  import babel_pkg::*;
(
  input  logic          clk,
  input  logic          rst_n,
  input  logic [7:0]    rx_data,
  input  logic          rx_valid,
  output logic [7:0]    tx_data,
  output logic          tx_start,
  input  logic          tx_busy,
  output logic          core_start,
  input  logic          core_done,
  input  logic          core_error,
  input  logic [DATA_W-1:0] core_result,
  output logic          imem_wr_en,
  output logic [31:0]   imem_wr_addr,
  output logic [7:0]    imem_wr_data,
  output logic          const_wr_en,
  output logic [4:0]    const_wr_idx,
  output logic [DATA_W-1:0] const_wr_data,
  output logic          table_wr_en,
  output logic [$clog2(TABLE_ENTRIES)-1:0] table_wr_idx,
  output logic [7:0]    table_wr_key,
  output logic [DATA_W-1:0] table_wr_value,
  output logic          vbuf_wr_en,
  output logic [$clog2(VBUF_ELEMS)-1:0] vbuf_wr_addr,
  output logic [DATA_W-1:0] vbuf_wr_data,
  output logic [2:0]    status_leds
);

  typedef enum logic [3:0] {
    S_CMD,
    S_IMEM_LEN0, S_IMEM_LEN1, S_IMEM_DATA,
    S_TBL_IDX, S_TBL_KEY, S_TBL_V0, S_TBL_V1, S_TBL_V2, S_TBL_V3,
    S_CST_IDX, S_CST_V0, S_CST_V1, S_CST_V2, S_CST_V3,
    S_VBUF_A0, S_VBUF_A1, S_VBUF_V0, S_VBUF_V1, S_VBUF_V2, S_VBUF_V3,
    S_REPLY0, S_REPLY1, S_REPLY2, S_REPLY3, S_REPLY4
  } st_e;

  st_e state;
  logic [15:0] imem_len, imem_cnt;
  logic [7:0]  tbl_idx, tbl_key;
  logic [31:0] val_shift;
  logic [4:0]  cst_idx;
  logic [15:0] vbuf_addr;
  logic [7:0]  reply_status;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_CMD; core_start <= 1'b0;
      imem_wr_en <= 1'b0; const_wr_en <= 1'b0; table_wr_en <= 1'b0; vbuf_wr_en <= 1'b0;
      tx_start <= 1'b0; tx_data <= '0; imem_wr_addr <= '0; imem_cnt <= '0;
      status_leds <= 3'b001;
    end else begin
      core_start <= 1'b0; imem_wr_en <= 1'b0; const_wr_en <= 1'b0;
      table_wr_en <= 1'b0; vbuf_wr_en <= 1'b0; tx_start <= 1'b0;
      if (core_done) status_leds <= core_error ? 3'b100 : 3'b010;

      unique case (state)
        S_CMD: if (rx_valid) unique case (rx_data)
          8'h01: state <= S_IMEM_LEN0;
          8'h02: state <= S_TBL_IDX;
          8'h03: state <= S_CST_IDX;
          8'h04: begin core_start <= 1'b1; status_leds <= 3'b011; end
          8'h05: begin reply_status <= {6'b0, core_error, core_done}; state <= S_REPLY0; end
          8'h06: state <= S_VBUF_A0;
          default: state <= S_CMD;
        endcase
        S_IMEM_LEN0: if (rx_valid) begin imem_len[7:0] <= rx_data; state <= S_IMEM_LEN1; end
        S_IMEM_LEN1: if (rx_valid) begin
          imem_len[15:8] <= rx_data; imem_cnt <= '0; imem_wr_addr <= '0; state <= S_IMEM_DATA;
        end
        S_IMEM_DATA: if (rx_valid) begin
          imem_wr_en <= 1'b1; imem_wr_data <= rx_data; imem_wr_addr <= {16'b0, imem_cnt};
          imem_cnt <= imem_cnt + 16'd1;
          if (imem_cnt + 16'd1 >= imem_len) state <= S_CMD;
        end
        S_TBL_IDX: if (rx_valid) begin tbl_idx <= rx_data; state <= S_TBL_KEY; end
        S_TBL_KEY: if (rx_valid) begin tbl_key <= rx_data; state <= S_TBL_V0; end
        S_TBL_V0: if (rx_valid) begin val_shift[7:0] <= rx_data; state <= S_TBL_V1; end
        S_TBL_V1: if (rx_valid) begin val_shift[15:8] <= rx_data; state <= S_TBL_V2; end
        S_TBL_V2: if (rx_valid) begin val_shift[23:16] <= rx_data; state <= S_TBL_V3; end
        S_TBL_V3: if (rx_valid) begin
          table_wr_en <= 1'b1; table_wr_idx <= tbl_idx[$clog2(TABLE_ENTRIES)-1:0];
          table_wr_key <= tbl_key; table_wr_value <= {rx_data, val_shift[23:0]}; state <= S_CMD;
        end
        S_CST_IDX: if (rx_valid) begin cst_idx <= rx_data[4:0]; state <= S_CST_V0; end
        S_CST_V0: if (rx_valid) begin val_shift[7:0] <= rx_data; state <= S_CST_V1; end
        S_CST_V1: if (rx_valid) begin val_shift[15:8] <= rx_data; state <= S_CST_V2; end
        S_CST_V2: if (rx_valid) begin val_shift[23:16] <= rx_data; state <= S_CST_V3; end
        S_CST_V3: if (rx_valid) begin
          const_wr_en <= 1'b1; const_wr_idx <= cst_idx;
          const_wr_data <= {rx_data, val_shift[23:0]}; state <= S_CMD;
        end
        S_VBUF_A0: if (rx_valid) begin vbuf_addr[7:0] <= rx_data; state <= S_VBUF_A1; end
        S_VBUF_A1: if (rx_valid) begin vbuf_addr[15:8] <= rx_data; state <= S_VBUF_V0; end
        S_VBUF_V0: if (rx_valid) begin val_shift[7:0] <= rx_data; state <= S_VBUF_V1; end
        S_VBUF_V1: if (rx_valid) begin val_shift[15:8] <= rx_data; state <= S_VBUF_V2; end
        S_VBUF_V2: if (rx_valid) begin val_shift[23:16] <= rx_data; state <= S_VBUF_V3; end
        S_VBUF_V3: if (rx_valid) begin
          vbuf_wr_en <= 1'b1; vbuf_wr_addr <= vbuf_addr[$clog2(VBUF_ELEMS)-1:0];
          vbuf_wr_data <= {rx_data, val_shift[23:0]}; state <= S_CMD;
        end
        S_REPLY0: if (!tx_busy) begin tx_data <= reply_status; tx_start <= 1'b1; state <= S_REPLY1; end
        S_REPLY1: if (!tx_busy && !tx_start) begin tx_data <= core_result[7:0]; tx_start <= 1'b1; state <= S_REPLY2; end
        S_REPLY2: if (!tx_busy && !tx_start) begin tx_data <= core_result[15:8]; tx_start <= 1'b1; state <= S_REPLY3; end
        S_REPLY3: if (!tx_busy && !tx_start) begin tx_data <= core_result[23:16]; tx_start <= 1'b1; state <= S_REPLY4; end
        S_REPLY4: if (!tx_busy && !tx_start) begin tx_data <= core_result[31:24]; tx_start <= 1'b1; state <= S_CMD; end
        default: state <= S_CMD;
      endcase
    end
  end

endmodule
