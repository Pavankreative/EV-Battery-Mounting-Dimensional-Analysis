# WS-13 · Design improvement

Revision 0.1 · **COMPLETED WITH LIMITATIONS** · DIGITAL SCOPE VERIFIED

[Main report](WS13_Design_Improvement_Report.docx) · [Supporting record](../../registers/dimensional/WS13_Dimensional_Comparison_Register.xlsx) · [All workstreams](../README.md)

## Objective

Compare position controls, service pairing and an opening change on a common basis.

## Inputs and dependencies

WS-09 allocation scenarios, WS-11 CAD and WS-12 station conventions with 10,000 common identities.

## Method and result

Compare A, B, C2, D and E using a common all-pose bound, explicit witnesses, matched samples, local footprint calculations and two STEP configurations.

E advances to development, A is the round fallback. The X-directed opening gives 0.254503 mm at B3 and leaves B2 governing at 0.221388 mm. Footprint loss at the head is 3.536%.

## Verification and replay

The isolated replay invokes the issued WS-13 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

The full-depth profile, transfer bound, guidance, structural effects, clamp behaviour and exchange import on NX still require qualification.
