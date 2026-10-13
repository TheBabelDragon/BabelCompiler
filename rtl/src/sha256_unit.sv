// Iterative SHA-256 (FIPS 180-4) — byte stream in, 256-bit digest out.
// Sequential W expand + 64 rounds per block. Multi-block + padding.
// Golden model: tests/test_sha256_model.py ≡ hashlib.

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

  function automatic logic [31:0] ROTR(input logic [31:0] x, input int n);
    ROTR = (x >> n) | (x << (32 - n));
  endfunction

  function automatic logic [31:0] K_ROM(input logic [5:0] t);
    logic [31:0] K [0:63];
    begin
      K[0]=32'h428a2f98;K[1]=32'h71374491;K[2]=32'hb5c0fbcf;K[3]=32'he9b5dba5;
      K[4]=32'h3956c25b;K[5]=32'h59f111f1;K[6]=32'h923f82a4;K[7]=32'hab1c5ed5;
      K[8]=32'hd807aa98;K[9]=32'h12835b01;K[10]=32'h243185be;K[11]=32'h550c7dc3;
      K[12]=32'h72be5d74;K[13]=32'h80deb1fe;K[14]=32'h9bdc06a7;K[15]=32'hc19bf174;
      K[16]=32'he49b69c1;K[17]=32'hefbe4786;K[18]=32'h0fc19dc6;K[19]=32'h240ca1cc;
      K[20]=32'h2de92c6f;K[21]=32'h4a7484aa;K[22]=32'h5cb0a9dc;K[23]=32'h76f988da;
      K[24]=32'h983e5152;K[25]=32'ha831c66d;K[26]=32'hb00327c8;K[27]=32'hbf597fc7;
      K[28]=32'hc6e00bf3;K[29]=32'hd5a79147;K[30]=32'h06ca6351;K[31]=32'h14292967;
      K[32]=32'h27b70a85;K[33]=32'h2e1b2138;K[34]=32'h4d2c6dfc;K[35]=32'h53380d13;
      K[36]=32'h650a7354;K[37]=32'h766a0abb;K[38]=32'h81c2c92e;K[39]=32'h92722c85;
      K[40]=32'ha2bfe8a1;K[41]=32'ha81a664b;K[42]=32'hc24b8b70;K[43]=32'hc76c51a3;
      K[44]=32'hd192e819;K[45]=32'hd6990624;K[46]=32'hf40e3585;K[47]=32'h106aa070;
      K[48]=32'h19a4c116;K[49]=32'h1e376c08;K[50]=32'h2748774c;K[51]=32'h34b0bcb5;
      K[52]=32'h391c0cb3;K[53]=32'h4ed8aa4a;K[54]=32'h5b9cca4f;K[55]=32'h682e6ff3;
      K[56]=32'h748f82ee;K[57]=32'h78a5636f;K[58]=32'h84c87814;K[59]=32'h8cc70208;
      K[60]=32'h90befffa;K[61]=32'ha4506ceb;K[62]=32'hbef9a3f7;K[63]=32'hc67178f2;
      K_ROM = K[t];
    end
  endfunction

  typedef enum logic [3:0] {
    S_IDLE, S_LOAD, S_PAD80, S_PADZERO, S_PADLEN,
    S_W0, S_WEXP, S_ROUND, S_ADDH, S_NEXT, S_DONE
  } state_t;

  state_t state;
  logic [31:0] H0,H1,H2,H3,H4,H5,H6,H7;
  logic [31:0] a,b,c,d,e,f,g,h;
  logic [31:0] W [0:63];
  logic [7:0]  M [0:63];
  logic [6:0]  m_idx;
  logic [63:0] bitlen;
  logic        final_block, extra_block;
  logic [5:0]  wi, ri;

  assign busy   = (state != S_IDLE) && (state != S_DONE);
  assign digest = {H0,H1,H2,H3,H4,H5,H6,H7};

  logic [31:0] s0, s1, t1, t2, ch, maj, S0, S1;

  always_comb begin
    s0 = ROTR(W[wi-15], 7) ^ ROTR(W[wi-15], 18) ^ (W[wi-15] >> 3);
    s1 = ROTR(W[wi-2], 17) ^ ROTR(W[wi-2], 19) ^ (W[wi-2] >> 10);
    S1 = ROTR(e, 6) ^ ROTR(e, 11) ^ ROTR(e, 25);
    ch = (e & f) ^ ((~e) & g);
    S0 = ROTR(a, 2) ^ ROTR(a, 13) ^ ROTR(a, 22);
    maj = (a & b) ^ (a & c) ^ (b & c);
    t1 = h + S1 + ch + K_ROM(ri) + W[ri];
    t2 = S0 + maj;
  end

  integer k;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_IDLE; done <= 1'b0; m_idx <= '0; bitlen <= '0;
      final_block <= 0; extra_block <= 0; wi <= 0; ri <= 0;
      H0<=0;H1<=0;H2<=0;H3<=0;H4<=0;H5<=0;H6<=0;H7<=0;
      for (k=0;k<64;k++) begin M[k]<=0; W[k]<=0; end
    end else begin
      done <= 1'b0;
      case (state)
        S_IDLE: if (start) begin
          H0<=32'h6a09e667; H1<=32'hbb67ae85; H2<=32'h3c6ef372; H3<=32'ha54ff53a;
          H4<=32'h510e527f; H5<=32'h9b05688c; H6<=32'h1f83d9ab; H7<=32'h5be0cd19;
          m_idx <= 0; bitlen <= 0; final_block <= 0; extra_block <= 0;
          for (k=0;k<64;k++) M[k] <= 0;
          state <= S_LOAD;
        end
        S_LOAD: begin
          if (byte_valid) begin
            M[m_idx[5:0]] <= byte_in;
            bitlen <= bitlen + 64'd8;
            if (m_idx == 7'd63) begin
              m_idx <= 0; final_block <= byte_last; state <= S_W0;
            end else begin
              m_idx <= m_idx + 1;
              if (byte_last) state <= S_PAD80;
            end
          end else if (byte_last && m_idx == 0 && bitlen == 0)
            state <= S_PAD80;
        end
        S_PAD80: begin
          M[m_idx[5:0]] <= 8'h80;
          extra_block <= (m_idx >= 7'd56);
          final_block <= (m_idx < 7'd56);
          state <= S_PADZERO;
        end
        S_PADZERO: begin
          for (k=0;k<64;k++)
            if (extra_block) begin if (k > m_idx) M[k] <= 0; end
            else if (k > m_idx && k < 56) M[k] <= 0;
          state <= extra_block ? S_W0 : S_PADLEN;
        end
        S_PADLEN: begin
          M[56]<=bitlen[63:56]; M[57]<=bitlen[55:48]; M[58]<=bitlen[47:40]; M[59]<=bitlen[39:32];
          M[60]<=bitlen[31:24]; M[61]<=bitlen[23:16]; M[62]<=bitlen[15:8];  M[63]<=bitlen[7:0];
          state <= S_W0;
        end
        S_W0: begin
          for (k=0;k<16;k++) W[k] <= {M[k*4], M[k*4+1], M[k*4+2], M[k*4+3]};
          wi <= 16; state <= S_WEXP;
        end
        S_WEXP: begin
          if (wi < 64) begin W[wi] <= s1 + W[wi-7] + s0 + W[wi-15]; wi <= wi + 1; end
          else begin a<=H0;b<=H1;c<=H2;d<=H3;e<=H4;f<=H5;g<=H6;h<=H7; ri<=0; state<=S_ROUND; end
        end
        S_ROUND: begin
          h<=g; g<=f; f<=e; e<=d+t1; d<=c; c<=b; b<=a; a<=t1+t2;
          if (ri==63) state <= S_ADDH; else ri <= ri + 1;
        end
        S_ADDH: begin
          H0<=H0+a; H1<=H1+b; H2<=H2+c; H3<=H3+d;
          H4<=H4+e; H5<=H5+f; H6<=H6+g; H7<=H7+h;
          state <= S_NEXT;
        end
        S_NEXT: begin
          if (extra_block) begin
            for (k=0;k<56;k++) M[k] <= 0;
            extra_block <= 0; final_block <= 1; state <= S_PADLEN;
          end else if (final_block) state <= S_DONE;
          else begin m_idx <= 0; state <= S_LOAD; end
        end
        S_DONE: begin done <= 1'b1; state <= S_IDLE; end
        default: state <= S_IDLE;
      endcase
    end
  end

endmodule
