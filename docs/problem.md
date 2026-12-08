# Beer fermentation: yield decline, alcohol, and flavour

## The engineering question

A brewery wants to know whether later batches in a production sequence convert fermentable sugar to ethanol less effectively, and whether that change coincides with a different flavour profile. The practical distinction is between a **slower fermentation** that eventually reaches specification and a **lower final conversion** that leaves more residual sugar or less alcohol. The same issue can appear in the volatile profile even when an endpoint such as gravity is close to specification. Treat the process stage and the finished product as separate comparisons.

Serial repitching is the reuse of harvested yeast in subsequent batches. If the recorded grouping represents repitch generation, it is a candidate explanation, not a causal conclusion. Initial wort composition, strain, yeast condition, process conditions, and production order can affect both fermentation performance and product quality.[1] Record what the groups actually mean before interpreting a trend.

## What to measure

- **Fermentation progress:** compare fermentable sugars, such as glucose and maltose, and the ethanol time course. Compare batches at the same process stage or endpoint, not merely at the last available sample. Keep missing endpoint measurements distinct from low values.
- **Yield:** ethanol mass formed divided by fermentable sugar mass consumed is one useful definition. State the mass basis and system boundary. Concentrations alone are not a mass balance when batch volume changes. Apparent attenuation, calculated from extract measurements on a stated basis, describes progress but is not the same quantity as ethanol yield.
- **Alcohol content:** report a measured ABV only when the measurement and units support it. An ethanol concentration, relative signal, or model score is not automatically ABV. Any conversion needs a known unit and measurement basis; label estimates as such.
- **Flavour:** track candidate markers such as acetaldehyde, diacetyl, and other volatiles at matched stages. A concentration or analytical signal does not by itself establish a perceived off-flavour. Interpretation needs appropriate units and a product-specific specification, validated sensory threshold, or tasting data.

## What measurements can and cannot answer

Start with **relative process changes** and **marker concentrations or signals, if their units are established**. Do not infer a quantitative loss of alcohol or an off-flavour incidence rate from an unidentified measurement scale. A useful comparison starts with matched initial and final measurements and a mass basis: `apparent ethanol yield = (ethanol mass at finish − ethanol mass at start) / (fermentable sugar mass at start − fermentable sugar mass at finish)`. This is a net yield over the chosen process boundary, not a yield inferred from an ethanol signal or PCA score. Use measured volumes or another verified mass basis if liquid volume changes.

A sample is a measurement; a batch is the experimental unit for batch-level comparisons. Several samples can share a batch and timestamp. Keep sample IDs and do not infer which measurements are paired from row order. For validation of a model intended for a new batch, keep each batch entirely on one side of the split and fit imputation, scaling, and component selection on training batches only. Report how many independent batches support the comparison.

## How to read the models

- **Linear interpolation** answers a local, within-batch gap-filling question. **Trimmed scores regression (TSR)** uses shared structure across variables. Compare the methods without blending the inputs or treating imputed values as new measurements. Report sensitivity to the missingness pattern.
- **PCA** summarizes patterns of co-variation. Scores show how samples or batches differ; loadings show which variables contribute. Colouring scores by time or batch group can distinguish process progression from group separation. Neither a score separation nor a large loading proves that one variable caused a change.
- **Legacy PLS** predicts elapsed fermentation day from the measurement panel. Replaying it checks the historical workflow; it does not validate ethanol yield, ABV, or off-flavour prediction. A model for those outcomes would need an explicitly defined target and an independent batch-level evaluation.
- **Synthetic release data** must use invented batch identifiers, trajectories, units, and missingness. A planted decline and flavour shift can exercise the analysis. It is not evidence that the actual brewery showed either effect.

See [methods and reproduction status](methods.md) for what the software computes and what it does not reproduce.

## Sources

[1] https://link.springer.com/article/10.1007/s13213-019-01493-4 — Serial re-pitching: effects on yeast physiology, fermentation performance, and quality
