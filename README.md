# Beer Fermentation

Python workflows for investigating an engineering question: **are successive batches merely slower, or do they finish with lower sugar conversion, lower ethanol yield, or a different flavour-marker profile?** Start with the [engineering guide](docs/problem.md) for what to measure and what not to infer. This repository contains **synthetic data only**. The planted effects are not evidence about a brewery.

## Run the synthetic workflow

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/). Initial setup downloads the locked dependencies from PyPI. The CLI itself does not use the network.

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

The staged-content guard blocks common data, binary, and generated paths, even when force-staged. Its only CSV exception is the exact reviewed fixture, checked by SHA-256. It checks the index and is not installed as a hook. It cannot recognize private information pasted into prose or source code; review staged content before committing.
