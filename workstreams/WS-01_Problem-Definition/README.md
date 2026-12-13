# WS-01 · Problem definition

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS01_EV_Battery_Tray_Problem_Definition.docx) · [Supporting record](../../src/analysis/WS01/ws01_nominal_check.py) · [All workstreams](../README.md)

## Objective

Determine the centred model references before applying deviations.

## Inputs and dependencies

Seat coordinates, local pin and slot dimensions, three bolt envelopes, tray width and rail opening.

## Method and result

Calculate triangle area by a cross product. Use radius differences and the capsule end extent for guide fit. Subtract the tray width from the rail opening and divide equally.

28,800 mm² support triangle, 300 mm pin pitch, 0.10 mm radial and side play, ±2.00 mm centred slot stroke, 0.50 mm bolt clearance, four 2.00 mm gaps and four zero offsets.

## Verification and replay

The isolated replay invokes the issued WS-01 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Centred rigid geometry only. Finite clearances permit other seated poses.
