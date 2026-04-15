# Supported motifs (current)

| Motif | Topology / notes |
|-------|-------------------|
| `voltage_divider` | Two resistors, one tap to ground |
| `rc_low_pass` | R series to node, C to ground |
| `rc_high_pass` | C series to node, R to ground |
| `pull_up_resistor` | R from positive rail to net; net name matches GPIO/I2C-style heuristic |
| `pull_down_resistor` | R from net to ground; net name matches GPIO/I2C-style heuristic |
| `decoupling_capacitor` | C between inferred positive rail and ground |
| `non_inverting_amplifier` | Op-amp `+`, `-`, `out`; Rf output→inv; Rg inv→GND |
| `inverting_amplifier` | `+` at GND; Rin to inv; Rf feedback |
| `voltage_follower` | Output net equals inverting input net |
| `comparator_like` | Both inputs off ground, no R feedback output→inv (low confidence) |
| `comparator_with_hysteresis` | Comparator-like op-amp with positive feedback resistor to non-inverting input |
| `active_low_pass` | Op-amp with parallel R/C feedback between output and inverting node |
| `transistor_switch` | NPN emitter at ground, base via series R |
| `relay_driver` | Same as switch with observed flyback diode heuristic |
| `emitter_follower` | BJT collector on rail, output inferred at emitter |
| `common_emitter_amplifier` | BJT collector load resistor + emitter degeneration resistor |
| `ac_coupling_capacitor` | Series capacitor between signal domains with inferred bias context |
| `low_side_nmos_switch` | MOSFET source at return, switched drain node |
| `bridge_rectifier` | Four diodes in degree-2 ring on four nets |
| `linear_regulator_stage` | Explicit regulator-like IN/OUT/GND pin mapping |
| `zener_shunt_regulator` | Series resistor feed into zener shunt to ground |
| `zener_clamp` | Zener/TVS-style shunt clamp to ground |
| `reverse_polarity_diode` | Series input diode on supply-style entry net |
| `bulk_smoothing_capacitor` | Large rail-to-ground capacitor candidate on DC rail |

## Pin conventions

- **Op-amp:** pin names `+`, `-`, `out` preferred; else three pins in order `+`, `-`, `out`.
- **BJT:** `c`, `b`, `e` or ordered collector, base, emitter.

## Inputs

- **JSON:** see `examples/*/circuit.json`.
- **SPICE subset:** two-terminal `R`, `C`, `L`, `V` lines only.
