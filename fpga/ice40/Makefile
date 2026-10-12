# BabelForge iCE40 build — yosys, nextpnr-ice40, icepack, iceprog

TOP      := babel_fpga_top
PKG      := ../../rtl/src/babel_pkg.sv
RTL      := ../../rtl/src
FPGA     := .
BUILD    := build
PCF      := ../constraints/icebreaker.pcf

SV_SRC := \
	$(PKG) \
	$(RTL)/imem.sv $(RTL)/scratchpad.sv $(RTL)/table_rom.sv $(RTL)/vbuf.sv \
	$(RTL)/host_if.sv $(RTL)/decoder.sv $(RTL)/vector_unit.sv \
	$(RTL)/stack_core.sv $(RTL)/babel_core.sv \
	$(FPGA)/uart_rx.sv $(FPGA)/uart_tx.sv $(FPGA)/host_bridge.sv \
	$(FPGA)/babel_fpga_top.sv

.PHONY: all prog clean

all: $(BUILD)/babel_fpga.bin

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/babel_fpga.json: $(SV_SRC) | $(BUILD)
	yosys -p "read_verilog -sv $(SV_SRC); synth_ice40 -top $(TOP) -json $@"

$(BUILD)/babel_fpga.asc: $(BUILD)/babel_fpga.json $(PCF)
	nextpnr-ice40 --up5k --package sg48 --json $< --pcf $(PCF) --asc $@

$(BUILD)/babel_fpga.bin: $(BUILD)/babel_fpga.asc
	icepack $< $@

prog: $(BUILD)/babel_fpga.bin
	iceprog $<

clean:
	rm -rf $(BUILD)
