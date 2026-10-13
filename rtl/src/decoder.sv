// 5-byte instruction decoder.

module decoder
  import babel_pkg::*;
(
  input  logic [7:0]   b0,
  input  logic [7:0]   b1,
  input  logic [7:0]   b2,
  input  logic [7:0]   b3,
  input  logic [7:0]   b4,
  output instr_t       instr
);

  logic [7:0] opcode_raw;
  logic [31:0] arg_raw;

  assign opcode_raw = b0;
  assign arg_raw = {b4, b3, b2, b1};

  always_comb begin
    instr.op      = opcode_e'(opcode_raw);
    instr.arg     = arg_raw;
    instr.valid   = 1'b1;
    instr.illegal = 1'b0;

    unique case (opcode_raw)
      OP_LOAD_CONST,
      OP_LOAD_LOCAL,
      OP_STORE_LOCAL,
      OP_POP,
      OP_ADD,
      OP_JUMP,
      OP_JUMP_IF_FALSE,
      OP_RETURN,
      OP_SHA256,
      OP_VLK,
      OP_VHK,
      OP_VSCAN: instr.illegal = 1'b0;
      default: instr.illegal = 1'b1;
    endcase

    if (opcode_raw == 8'h00)
      instr.illegal = 1'b1;
  end

endmodule
