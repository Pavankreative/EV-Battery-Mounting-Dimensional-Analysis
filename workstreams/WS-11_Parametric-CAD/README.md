# WS-11 · CAD assembly

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS11_CAD_Assembly_Report.docx) · [Supporting record](../../registers/dimensional/WS11_CAD_Registers.xlsx) · [All workstreams](../README.md)

## Objective

Translate nominal interfaces into independently inspectable parametric solids.

## Inputs and dependencies

WS-01 nominal geometry, frozen parameters, interface and reference-point definitions.

## Method and result

Generate components in local frames, position the occurrences in G, export AP242 and reimport. Check station geometry, contacts and a vertical tray sweep with fasteners suppressed.

420 × 288 × 28 mm nominal envelope. Ten bodies and 45 unique pairs. The issued STEP has 196,003 bytes.

## Verification and replay

The isolated replay invokes the issued WS-11 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Pin extent, support geometry, rail sections, bolt envelopes and receiver guidance are simplified. Material, loading, native NX and physical checks remain open.
