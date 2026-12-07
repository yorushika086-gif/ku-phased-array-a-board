# What was removed from host tools

- Vendor **INIT_TABLE** register/value sequences (firmware + Python).
- Device simulator `arw97521_sim.py` (full register behavioral model).
- Expected **READBACK** golden values tied to that init sequence.
- Datasheet AC timing constant block from `arw97521.h`.
- Citations of private vendor init PDFs / internal soft project names.

Fill `INIT_TABLE` (or `init_table.example.json`) from your own licensed documentation before lab use.
