# Data and identity rules

| Record | Unit of observation | Interpretation |
|---|---|---|
| [Primitive schedule](../synthetic/DTE01_Primitive_Schedule.csv) | One bounded scalar input | Read the row unit. Position, size, slope and form have different dimensions. |
| [STS schedule](../synthetic/STS_Parameter_Schedule.csv) | One synthetic marginal | Shared factors and independent loadings link the 123 deviations. Blank production fields stay open. |
| [Classification transitions](../synthetic/classification_transitions.csv) | One of 10,000 primary draws | Join on trial within seed 20261203. The hash identifies the input vector. Campaign and serial labels are synthetic. |
| [Design comparison](../synthetic/trials.csv) | Same trial, five designs | State retains the historical classification. L is a certificate for that pair. Pose bounds bracket one evaluated pose. All lengths are mm. |
| [Station summary](../../analysis/design-improvement/stations.csv) | Characteristic and pose group | Analytical envelopes and sample statistics answer different questions. G is gap and F is flush. |
| [Acquisition templates](../templates/) | Prospective observations | Empty readings are pending. Nominal targets and method settings are instructions for comparison only. |

The WS-07 pass interval is [P/N, (P+U)/N] where U is the unresolved count. Preserve U when grouping. WS-13 design-specific decisions leave the original states intact. [Summary](../../analysis/monte-carlo/WS08/summary.csv)
