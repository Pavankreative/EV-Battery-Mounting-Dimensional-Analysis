# WS-03 · Functional GD&T and datums

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS03_GDT_Datum_Strategy.docx) · [Supporting record](../../registers/gdt/WS03_GDT_Registers.xlsx) · [All workstreams](../README.md)

## Objective

Define functional inspection frames for the cradle and removable tray.

## Inputs and dependencies

WS-02 feature IDs, 29 interfaces, inspection candidates and a proposed seating sequence.

## Method and result

Map the seat targets to a primary plane, the round locator to a secondary axis and the second pin or straight slot flanks to clocking. Check loss and redundancy of constraints.

Cradle A–B–C and tray D–E–F, 35 proposed provisions, 12 inspection methods, six standard-review questions and seven open items.

## Verification and replay

The isolated replay invokes the issued WS-03 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Standard selection, simulator transfer, notation and release remain open. Keep ASME and ISO interpretations separate.
