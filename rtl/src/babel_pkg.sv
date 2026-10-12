// BabelForge ISA v0.1 package — frozen opcode numbers and parameters.
// See spec/babel_isa.md and spec/rtl.md.

package babel_pkg;

  parameter int IMEM_BYTES     = 8192;
  parameter int SCRATCH_WORDS  = 256;
  parameter int VBUF_ELEMS     = 1024;
  parameter int TABLE_ENTRIES  = 64;
  parameter int CONST_POOL     = 32;
  parameter int DATA_W         = 32;
  parameter int INSTR_BYTES    = 5;

  typedef enum logic [7:0] {
    OP_LOAD_CONST     = 8'd1,
    OP_LOAD_LOCAL     = 8'd2,
    OP_STORE_LOCAL    = 8'd3,
    OP_LOAD_GLOBAL    = 8'd4,
    OP_POP            = 8'd5,
    OP_BUILD_TUPLE    = 8'd10,
    OP_BUILD_LIST     = 8'd11,
    OP_BUILD_MAP      = 8'd12,
    OP_GET            = 8'd13,
    OP_LEN            = 8'd14,
    OP_CONCAT         = 8'd15,
    OP_JOIN           = 8'd16,
    OP_LOOKUP         = 8'd20,
    OP_HAS_KEY        = 8'd21,
    OP_MAP_SEQ        = 8'd30,
    OP_FOLD           = 8'd31,
    OP_UPPER          = 8'd40,
    OP_SLICE          = 8'd41,
    OP_CHAR_AT        = 8'd42,
    OP_STR_EQ         = 8'd43,
    OP_IS_EMPTY       = 8'd44,
    OP_ADD            = 8'd50,
    OP_INT_TO_STR     = 8'd51,
    OP_STR_TO_INT     = 8'd52,
    OP_JUMP           = 8'd60,
    OP_JUMP_IF_FALSE  = 8'd61,
    OP_JUMP_IF_TRUE   = 8'd62,
    OP_NOT            = 8'd63,
    OP_SCAN_LONGEST   = 8'd70,
    OP_SHA256         = 8'd71,
    OP_MAKE_CLOSURE   = 8'd80,
    OP_CALL           = 8'd81,
    OP_RETURN         = 8'd82,
    OP_VLK            = 8'd100,
    OP_VHK            = 8'd101,
    OP_VMAP           = 8'd102,
    OP_VADD           = 8'd103,
    OP_VSEL           = 8'd104,
    OP_VSCAN          = 8'd105
  } opcode_e;

  typedef struct packed {
    opcode_e          op;
    logic [31:0]      arg;
    logic             valid;
    logic             illegal;
  } instr_t;

  typedef enum logic [1:0] {
    ST_IDLE    = 2'd0,
    ST_RUN     = 2'd1,
    ST_DONE    = 2'd2,
    ST_ERROR   = 2'd3
  } state_e;

endpackage
