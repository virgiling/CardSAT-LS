# CardSAT-LS

## Build

Requirements: CMake 3.15 or newer, GNU Make, and a C++20 compiler.

Build the optimized solver:

```bash
make release
```

The executable is `build/cardsat`. `make install` copies it to `bin/cardsat`.

The release build uses host-specific instructions and interprocedural
optimization. For a portable binary:

```bash
cmake -S . -B build-portable -DCMAKE_BUILD_TYPE=Release \
  -DCARDSAT_NATIVE_OPTIMIZATION=OFF
cmake --build build-portable --parallel
```

Build the conversion tools:

```bash
make tools
```

This creates `tools/maxSAT_to_KNF/maxSAT2KNF` and
`tools/wecnf_to_wcnf/wecnf_to_wcnf`.

## Run

```bash
./build/cardsat path/to/instance.knf
./build/cardsat --mode 1 path/to/instance.knf
./build/cardsat --help
```

Mode 0 is the default local search. It can find a satisfying assignment but
cannot prove UNSAT. Mode 1 uses the vendored CCDCL backend.

The solver prints one of these status lines:

```text
s SATISFIABLE
s UNSATISFIABLE
s UNKNOWN
```

A SAT result is followed by a `v` line with the model. Normal completion
returns exit code 0 for all three statuses. Parse the `s` line. Do not use the
exit code as the SAT result.

### Default configuration

For new runs, use the defaults in [include/options.def](include/options.def).
`./build/cardsat --help` lists them. Pass `--verbose 1` to print the values
used for a run.

Mode 0 enables preprocessing, backbone initialization and swaps by default.
The first assignment is all false. The backbone rule applies on restart.
The main branch also enables local weight transfer.

### KNF input

```text
p knf <variables> <rows>
k <degree> <lit1> <lit2> ... <litN> 0
<lit1> <lit2> ... <litN> 0
```

A row that starts with `k` requires at least `degree` of its literals to be
true. A CNF clause has degree 1. Example:

```text
p knf 3 2
1 -2 0
k 2 1 2 3 0
```

## Experiments

To [generate the table and figures](#make-the-table-and-figures) from the
archived CSVs, only the Python dependencies are needed. See the
[data notes](data/README.md) for the scope of the results.

Install the Python dependencies:

```bash
uv sync --frozen
```

### Prepare the benchmarks

The benchmark archives are not included. Obtain the input files first.

For MaxSAT24, extract the unweighted instances as `<Name>.wcnf`. The list
selects the 368 table instances. The converter uses the CSV `cost` and
counts soft clauses in each input.

```bash
make tools
mkdir -p /path/to/knf
uv run python script/MaxSAT_to_KNF.py \
  --wcnf-dir /path/to/wcnf \
  --csv data/maxsat-2024-bounds.csv \
  --instance-list data/csv/MaxSAT24/satvbs.txt \
  --output-dir /path/to/knf \
  --jobs 10
```

MVC starts from DIMACS graphs:

```bash
uv run python script/MVC_to_MaxSAT.py \
  '/path/to/graphs/*.dimacs' \
  --output-dir /path/to/wcnf \
  --max-workers 10
uv run python script/MaxSAT_to_KNF.py \
  --wcnf-dir /path/to/wcnf \
  --csv data/mvc-bounds.csv \
  --output-dir /path/to/knf \
  --jobs 10
```

For new WSNO runs, extract `wsno.zip` from the
[LS-PBO benchmark archive](https://lcs.ios.ac.cn/~caisw/Resource/LS-PBO/benchmark/).
Use the ECNF files under `wsno/2/ecnf` and `wsno/4/ecnf`. They already
encode non-unit coefficients with auxiliary variables.

```bash
uv run python script/WSNO_to_KNF.py \
  --ecnf-dir /path/to/wsno \
  --csv data/wsno-bounds.csv \
  --output-dir /path/to/knf
```

The converter keeps each hard row's degree and requires at least
`UnsatBound - 1` satisfied soft units.

DES starts from directories that contain `mobsfile`, `faultfile`, and
`ccfile.N`:

```bash
uv run python script/DES_to_KNF.py \
  --base_dir /path/to/DES \
  --output_dir /path/to/knf \
  --threads 10 \
  --generate_cnf
```

SAT25 uses an external CCDCL cardinality-extraction step. This repository does
not include that script.

Without `--instance-list`, `MaxSAT_to_KNF.py` uses the MVC convention.
It sets `B = SoftUnits - UnsatBound + 1` and skips rows where either `B` or
`UnsatBound - 1` is smaller than 2. The converter treats soft clauses as
unit weight.

### Run a benchmark

Example for the default configuration on MaxSAT24. Use a separate results
directory for each run.

```bash
JOBS=10 TIMEOUT_SECONDS=3600 MEMORY_LIMIT_KIB=31457280 \
  INSTANCE_LIST=data/csv/MaxSAT24/satvbs.txt \
  bash script/run_experiments.sh \
  ./build/cardsat /path/to/knf /path/to/results --verbose 1
```

The runner reads `<benchmark-dir>/satvbs.txt` by default. Set `INSTANCE_LIST`
to use another list. The environment variables are:

- `JOBS`: number of parallel solver processes.
- `TIMEOUT_SECONDS`: wall-clock limit per instance, enforced by the runner.
  The solver's `--cutoff` option alone does not stop a run.
- `MEMORY_LIMIT_KIB`: virtual-memory limit per process. `0` disables it.
- `TIMEOUT_COMMAND`: timeout command. Use `gtimeout` on macOS.
- `INSTANCE_LIST`: instance list path.

The runner first tries the exact list entry, then appends `.knf` if needed.
It uses the original entry for the log hash and the CSV instance name.
Each run log records the input path, time limit, command, solver output,
`time -p` output and exit status. Rerunning an entry overwrites its log.

Check a SAT model separately against the input KNF.

```bash
c++ -std=c++20 -O2 script/validate_knf_model.cpp -o build/validate_knf_model
./build/validate_knf_model /path/to/instance.knf /path/to/run.log
```

The runner requires Bash, `sha256sum`, `/usr/bin/time`, FIFO support, and
`ulimit -v` support when a memory limit is set.

### Convert logs to statistics CSV

```bash
uv run python script/stats_to_csv.py \
  --result-dir /path/to/results \
  --instance-list data/csv/MaxSAT24/satvbs.txt \
  --output output/cardsat-new_stats.csv \
  --cutoff 3600 \
  --summary-json output/cardsat-new-summary.json
```

Pass the same instance list used by the runner. The script reads the solver's
`s` line, the final `real` time, and the runner exit status. It writes
`Instance,Result,Time,Best,Mono`. The CSV records elapsed time when
available. The summary charges `2 x cutoff` for each unknown result.
`Best` and `Mono` are written as `No`. The table and figures ignore them.

The command prints `#All`, `#SAT`, `#UNSAT`, `#Solved`, `#Unsolved`, PAR-2,
and diagnostic counts. `--summary-json` is optional.

For the 896-instance integration corpus, use `data/csv/SAT25/satvbs-all.txt`
for SAT25. The ordinary `satvbs.txt` files select the 814-instance main corpus.

### Make the table and figures

The scripts read `data/csv/<benchmark>/*_stats.csv`. Run them from the
repository root:

```bash
mkdir -p output
uv run python script/draw/table_1.py > output/table_1.tex
uv run python script/draw/figure_1.py
uv run python script/draw/figure_2.py
uv run python script/draw/figure_3.py
```

Outputs:

- `table_1.py`: table on standard output.
- `figure_1.py`: `output/All-Bench-All-Solver.pdf`.
- `figure_2.py`: `output/CardSAT-LS-Total.pdf`.
- `figure_3.py`: `output/CCDCL-LS_vs_CCDCL.pdf`.

For complete solvers, `#Solved` is `#SAT + #UNSAT`.

## Citation

Paper: [IJCAI proceedings](https://www.ijcai.org/proceedings/2026/251).
Repository version: [data/CardSAT-LS.pdf](data/CardSAT-LS.pdf).
DOI: [10.24963/ijcai.2026/251](https://doi.org/10.24963/ijcai.2026/251).

Shuli Hu, Dian Ling, Jiaqi Li, and Minghao Yin. "Towards Cardinality-Aware
Local Search for SAT with Cardinality Constraints." In Proceedings of the
Thirty-Fifth International Joint Conference on Artificial Intelligence
(IJCAI-26), pages 2256-2264, 2026.

BibLaTeX entry: [CITATION.bib](CITATION.bib).
