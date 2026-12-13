# WS-02 · Dimensional architecture

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS02_Dimensional_Architecture.docx) · [Supporting record](../../registers/dimensional/WS02_Architecture_Registers.xlsx) · [All workstreams](../README.md)

## Objective

Connect physical features to failure modes and measurements.

## Inputs and dependencies

WS-01 envelope, component interfaces and four functional groups.

## Method and result

Trace each component surface or axis to a contact, clearance, inspection station or output. Check foreign keys across contributor and interface tables.

57 features, 29 interfaces, 189 contributors and 576 interface inputs across F1–F4.

## Verification and replay

The isolated replay invokes the issued WS-02 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Contributor count includes derived and linked quantities. Statistical independence would overcount variation.
