# BabelForge core — synthesis / STA constraints template (Sprint 9)
# 50 MHz baseline (20 ns period)

create_clock -name clk -period 20.0 [get_ports clk]

set_false_path -from [get_ports rst_n]

set_input_delay  2.0 -clock clk [get_ports rst_n]
set_input_delay  2.0 -clock clk [get_ports uart_rx]
set_output_delay 2.0 -clock clk [get_ports uart_tx]
set_output_delay 2.0 -clock clk [get_ports done]
set_output_delay 2.0 -clock clk [get_ports error]

set_clock_uncertainty 0.15 [get_clocks clk]
