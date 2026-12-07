# Bring-up lessons (public)

These notes summarize mistakes that cost calendar time. They are written for other students doing similar boards — without dumping the full lab report.

## 1. CPLD JTAG on the wrong pins

**Symptom:** Lattice Programmer scanned a demo board fine, but this board always failed to show a valid Device ID.

**Cause:** The schematic connected TMS/TCK/TDI/TDO to ordinary I/O pins instead of the MachXO2 hard TAP pins on the TQFP-100 package.

**What we tried:** Fly-wire to the correct TAP, isolate old traces, check programmer VCC reference and ground, compare against a known-good demo.

**Outcome:** Still no trustworthy ID on this assembly. **CPLD was abandoned.** MCU SPI now drives the TR chips directly. A future PCB spin should hard-wire the TAP correctly and treat JTAG as a first-class review item.

## 2. Buck feedback resistors

**Symptom:** 3.3 V / 1.2 V rails came up at the wrong levels from the TPS65261 supplies.

**Fix:** Correct the feedback divider resistors to the values required for those outputs.

**Follow-on:** One board still misbehaved after the resistor change (suspect DCDC rework / cold joints) and damaged an MCU — rework quality matters as much as the calculated ratio.

## 3. Combiner-path T/R switch polarity

**Symptom:** The combiner TR path and the main array disagreed on TX vs RX sense.

**Cause:** An external switch on the combiner TR site had RF1/RF2 tied opposite to the array’s TX/RX mapping.

**Fix:** Remove that switch for array bring-up so the whole array can be configured with one TR sense. Document polarity in the next schematic review.

## Takeaways

1. Cross-check every JTAG net against the **package migration / pinout PDF**, not only the symbol names.
2. Power trees need a **bring-up checklist** before attaching beamformer ICs.
3. Extra characterize paths are valuable — until their T/R sense silently disagrees with the array.
