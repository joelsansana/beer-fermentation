# Beer fermentation: behind schedule or below target?

A batch is behind its usual fermentation curve. **Should the operator watch it more closely, or should quality investigate a lower final conversion?** This case shows why the same early signal can lead to different decisions. All examples are synthetic; this is not a brewery result or a live deployment.

![Synthetic fermentation case: both batches trigger review at 48 hours; only one misses the endpoint screen at 168 hours.](docs/figures/fermentation-case.svg)

## The operator sees one signal; quality sees two outcomes

1. **At 48 hours, review both runs.** Compare batches from a common start event against six comparable reference runs. A review is triggered after two scheduled readings more than 4 g/L below the reference range. First check whether the signal is current and the batch has been aligned correctly. The alert does not predict a failure or change the process automatically.
2. **At 168 hours, check the measured endpoint.** The slow run consumed **74.2 g/L** of sugar at **0.46 g/g** apparent ethanol yield and met the example screen. The other run consumed **59.6 g/L** at **0.34 g/g** and missed the screen. In a plant, quality would review the assays and the mass balance before deciding what to do with the batch. A missing endpoint is an open item, not a miss.
3. **Investigate flavour separately.** The second run also had a higher invented diacetyl measurement. That flags a lab or sensory follow-up; it does not establish that the beer tasted different. The yield calculation assumes constant liquid volume and is not ABV.

## From analysis to a plant pilot

The Python replay separates when a sample was taken from when its result became available. Tests show that later observations cannot change the call at 48 hours, and that a missing or delayed measurement is not silently filled. The [pilot plan](docs/pilot.md) covers the historian and lab data to ask for, who would own the alert, and how to measure whether it helps before rolling it out to another line.

The supporting [chemometrics work](docs/methods.md) covers missing values, PCA, functional PCA and PLS. Replaying the legacy PLS exposed a validation problem: training and test rows could share a batch. The alternative separates whole batches. It estimates elapsed day, not end-of-batch quality, and is not part of the alert above. The [engineering guide](docs/problem.md) explains the measurement and mass-balance assumptions.

## Replay the shift, then reveal the endpoint

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/). Initial setup downloads the locked dependencies from PyPI. The renderer takes no data input and does not use the network.

```sh
uv run --locked python -m beer_fermentation.batch_case --as-of 48
uv run --locked python -m beer_fermentation.batch_case --as-of 168
mkdir -p outputs
uv run --locked python scripts/render_case_study.py --output outputs/fermentation-case.svg
```

## Run the supporting chemometrics workflow

This example uses a separate synthetic CSV with irregular sampling, replicates and missing measurements. It is not the fixed-checkpoint case plotted above.

```sh
uv sync --locked
mkdir -p outputs
sample=data/synthetic/fermentation.csv
set -- --features sugar_g_l --features ethanol_g_l --features diacetyl_mg_l
uv run --locked python -m beer_fermentation prepare "$sample" "$@" \
  --method linear --output outputs/linear.csv
uv run --locked python -m beer_fermentation prepare "$sample" "$@" \
  --method tsr-python --rank 2 --output outputs/tsr-python.csv
uv run --locked python -m beer_fermentation analyze outputs/linear.csv "$@" \
  --variant linear --output outputs/pca-linear.json
uv run --locked python -m beer_fermentation analyze outputs/tsr-python.csv "$@" \
  --variant tsr-python --output outputs/pca-tsr-python.json
uv run --locked python -m beer_fermentation fpca "$sample" "$@" \
  --output outputs/fpca-python.json
uv run --locked python -m beer_fermentation pls outputs/linear.csv "$@" \
  --components 2 --output outputs/pls.json
uv run --locked python -m beer_fermentation generate --output outputs/regenerated.csv
```

Run the block in a POSIX-compatible shell. Repeat with unused output paths: the CLI never truncates an existing file. `python -m beer_fermentation demo` inside the project environment prints a smaller in-memory PCA example.

### Input and interpretation

- Inputs are UTF-8 CSV with a header. Default keys are `batch_id,time,sample_id`; override with `--batch-column`, `--time-column` and `--sample-column`. Sample IDs must be unique; multiple samples at a batch/time are valid. Features are selected explicitly in report order. Use `--day-column` for PLS when the time key is not measured in days. Do not select any day proxy, batch grouping or sample code as a predictor.
- `prepare` accepts empty measurement cells. It leaves keys and all other fields unchanged and only fills selected blanks. Linear interpolation runs within each batch and does not extrapolate. `tsr-python` is an independent trimmed scores regression **alternative**, not the original MATLAB routine.
- `analyze` performs sample-standardized PCA on complete selected measurements. `--variant` is a caller-supplied provenance label only: use `linear`, `tsr` (an existing historical export), or `tsr-python` (this tool's alternative). Scores preserve row order and decoded keys. See [methods and reproduction status](docs/methods.md) for scaling and output details.
- `fpca` accepts blanks and returns fitted curves, score vectors, eigenfunctions and curve summaries for each selected variable. It is a **Python alternative to JMP Functional Data Explorer**, not a reproduction of JMP's fitting settings or formulas.
- `pls` predicts **elapsed day**, not fermentation yield, ABV or sensory results. Default validation holds out one whole batch at a time at a fixed rank. The example uses within-batch interpolation and therefore scores **retrospective**, not online, day estimation. Do not use globally imputed or scaled inputs for a new-batch evaluation. Historical row-order mode is available for comparison only.

The synthetic CSV contains invented batch identifiers, uneven time points, replicate observations and blanks. Sugar and ethanol are in invented g/L measurements, the flavour marker in invented mg/L, and other channels in arbitrary units. The generator is deterministic and was not fitted to the original study. It plants lower final sugar conversion, less ethanol per gram of sugar consumed and a higher late diacetyl marker. It does not simulate ABV or tasting outcomes.

## Validation and release boundary

The [methods and reproduction status](docs/methods.md) distinguishes checked results, Python alternatives, and unported exploratory work. No real measurements, identifiers, fitted artifacts, or historical result tables are distributed. Outputs from a private input can themselves be sensitive; keep them out of Git.

```sh
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
python3 -B scripts/check_git_content.py --staged
```

The staged-content guard blocks common data, binary, and generated paths, even when force-staged. It allows exactly one synthetic CSV fixture and the generated SVG above, by path and SHA-256. It checks the index and is not installed as a hook. It cannot recognize private information pasted into prose or source code; review staged content before committing.
