# Source guide

The named workstream scripts here are byte-preserved review copies. They import siblings and locate data using their original layouts. Use the [archive replay](../docs/methodology/README.md) for execution.

- [Models](models/WS13/) contains the design debit, parametric export, comparison and decision implementations.
- [Analysis](analysis/) covers the common pose, population generator, refinement, allocation and capability logic.
- [Geometry](geometry/) contains the WS-11 part builders and WS-12 extraction code.
- [Reconciliation](utilities/verify_numbers.py) recomputes the independent numerical comparisons.
- [Presentation code](visualization/) converts component solids, generates the offline viewer, exports the figures and builds the animations. These programs use the public layout directly.

Scripts under [regression](../tests/regression/) and per-stage verification directories retain their historical dependencies. The two public Python entry points are [check.py](../tests/verification/check.py) and [replay.py](../tests/verification/replay.py).
