// Scalar stack core — subset of Babel ISA for Sprint 7.
// See spec/rtl.md.

module stack_core
  import babel_pkg::*;
#(
  parameter int W = DATA_W
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              go,
  output logic              done,
  output logic              error,
  output logic [W-1:0]      result,
  output logic [31:0]       imem_addr,
  input  logic [7:0]        imem_b0,
  input  logic [7:0]        imem_b1,
  input  logic [7:0]        imem_b2,
  input  logic [7:0]        imem_b3,
  input  logic [7:0]        imem_b4,
  input  logic [W-1:0]      const_pool [0:CONST_POOL-1],
  output logic              sp_we,
  output logic [$clog2(SCRATCH_WORDS)-1:0] sp_addr,
  output logic [W-1:0]      sp_wdata,
  input  logic [W-1:0]      sp_rdata,
  output logic              vec_start,
  output logic              vec_is_lookup,
  output logic [15:0]       vec_len,
  input  logic              vec_done,
  input  logic              vec_busy
);

  logic [31:0] pc;
  logic [15:0] stack_top;
  logic [15:0] nlocals;

  instr_t instr;
  decoder u_dec (
    .b0(imem_b0), .b1(imem_b1), .b2(imem_b2), .b3(imem_b3), .b4(imem_b4),
    .instr(instr)
  );

  assign imem_addr = pc * INSTR_BYTES;

  typedef enum logic [2:0] {
    C_IDLE, C_FETCH, C_EXEC, C_VEC_WAIT, C_DONE, C_ERROR
  } cstate_e;
  cstate_e cstate;

  logic [$clog2(SCRATCH_WORDS)-1:0] tos_addr;
  assign tos_addr = stack_top[$clog2(SCRATCH_WORDS)-1:0] - 1;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cstate    <= C_IDLE;
      pc        <= '0;
      stack_top <= '0;
      nlocals   <= '0;
      done      <= 1'b0;
      error     <= 1'b0;
      result    <= '0;
      sp_we     <= 1'b0;
      sp_addr   <= '0;
      sp_wdata  <= '0;
      vec_start <= 1'b0;
      vec_is_lookup <= 1'b0;
      vec_len   <= '0;
    end else begin
      sp_we     <= 1'b0;
      vec_start <= 1'b0;
      done      <= 1'b0;

      unique case (cstate)
        C_IDLE: begin
          if (go) begin
            pc <= '0; stack_top <= '0; nlocals <= '0; error <= 1'b0;
            cstate <= C_FETCH;
          end
        end
        C_FETCH: cstate <= C_EXEC;
        C_EXEC: begin
          if (instr.illegal) begin
            error <= 1'b1; cstate <= C_ERROR;
          end else unique case (instr.op)
            OP_LOAD_CONST: begin
              sp_addr <= stack_top[$clog2(SCRATCH_WORDS)-1:0];
              sp_wdata <= const_pool[instr.arg[4:0]];
              sp_we <= 1'b1;
              stack_top <= stack_top + 16'd1;
              pc <= pc + 32'd1; cstate <= C_FETCH;
            end
            OP_POP: begin
              if (stack_top > nlocals) stack_top <= stack_top - 16'd1;
              pc <= pc + 32'd1; cstate <= C_FETCH;
            end
            OP_ADD: begin
              stack_top <= stack_top - 16'd1;
              pc <= pc + 32'd1; cstate <= C_FETCH;
            end
            OP_JUMP: begin
              pc <= instr.arg; cstate <= C_FETCH;
            end
            OP_JUMP_IF_FALSE: begin
              stack_top <= stack_top - 16'd1;
              pc <= pc + 32'd1; cstate <= C_FETCH;
            end
            OP_RETURN: begin
              if (stack_top > nlocals) begin
                sp_addr <= tos_addr;
                result <= sp_rdata;
              end else result <= '0;
              done <= 1'b1; cstate <= C_DONE;
            end
            OP_VLK, OP_VHK: begin
              vec_is_lookup <= (instr.op == OP_VLK);
              vec_len <= instr.arg[15:0];
              vec_start <= 1'b1;
              cstate <= C_VEC_WAIT;
            end
            OP_VSCAN: begin
              vec_is_lookup <= 1'b1;
              vec_len <= instr.arg[15:0];
              vec_start <= 1'b1;
              cstate <= C_VEC_WAIT;
            end
            default: begin error <= 1'b1; cstate <= C_ERROR; end
          endcase
        end
        C_VEC_WAIT: begin
          if (vec_done && !vec_busy) begin
            pc <= pc + 32'd1; cstate <= C_FETCH;
          end
        end
        C_DONE: if (!go) cstate <= C_IDLE;
        C_ERROR: begin
          error <= 1'b1; done <= 1'b1;
          if (!go) cstate <= C_IDLE;
        end
        default: cstate <= C_IDLE;
      endcase
    end
  end

endmodule
