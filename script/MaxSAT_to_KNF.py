import argparse
import csv
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path


def load_bounds(csv_path, instance_list=None):
    with open(csv_path, encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))

    bounds = {}
    if instance_list is not None:
        # MaxSAT24: the manifest selects the instances. The converter counts
        # soft clauses in the input, so the historical SoftUnits field is unused.
        costs = {row["Name"]: row["cost"] for row in rows}
        if len(costs) != len(rows):
            raise ValueError("Duplicate Name in bounds CSV")
        for entry in Path(instance_list).read_text().splitlines():
            entry = entry.strip()
            if not entry or entry.startswith("#"):
                continue
            name = entry.removesuffix("-sat")
            if name == entry or name not in costs:
                raise ValueError(f"Expected a known <Name>-sat entry, got {entry}")
            if name in bounds:
                raise ValueError(f"Duplicate instance: {entry}")
            cost = int(costs[name])
            if cost <= 0:
                raise ValueError(f"Expected positive cost for {entry}")
            bounds[name] = cost
        if not bounds:
            raise ValueError("Empty instance list")
    else:
        for row in rows:
            degree = int(row["UnsatBound"]) - 1
            bound = int(row["SoftUnits"]) - degree
            if degree >= 2 and bound >= 2:
                bounds[row["Name"]] = bound
    return bounds


def convert_single_formula(task):
    b, bound, wcnf_dir, output_dir = task
    converter = "./tools/maxSAT_to_KNF/maxSAT2KNF"
    in_file = f"{wcnf_dir}/{b}.wcnf"
    ofile_sat = f"{output_dir}/{b}-sat.knf"

    try:
        if not Path(in_file).is_file():
            raise FileNotFoundError(f"Missing input: {in_file}")
        subprocess.run(
            [converter, in_file, "-MaxSAT2KNF", ofile_sat, "-add_bound", str(bound)],
            check=True,
        )
        return (b, True, None)
    except (OSError, subprocess.CalledProcessError) as e:
        return (b, False, str(e))


def convertmax2knf(wcnf_dir, csv_path, output_dir, max_workers=20, instance_list=None):
    bounds = load_bounds(csv_path, instance_list)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    tasks = [(name, bound, wcnf_dir, output_dir) for name, bound in bounds.items()]

    completed = 0
    failed = []
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(convert_single_formula, task): task for task in tasks
        }
        for future in as_completed(futures):
            name, success, error = future.result()
            completed += 1
            if success:
                print(f"[{completed}/{len(tasks)}] Completed: {name}")
            else:
                print(f"[{completed}/{len(tasks)}] Failed: {name} - {error}")
                failed.append(name)

    if failed:
        raise RuntimeError(f"{len(failed)} of {len(tasks)} conversions failed")


def main():
    parser = argparse.ArgumentParser(description="Convert MaxSAT WCNF to KNF format")
    parser.add_argument(
        "-w", "--wcnf-dir", required=True, help="Directory containing .wcnf input files"
    )
    parser.add_argument(
        "-c", "--csv", required=True, help="CSV file with formula bounds"
    )
    parser.add_argument(
        "--instance-list",
        help="MaxSAT24 list of <Name>-sat entries. Use the CSV cost column directly.",
    )
    parser.add_argument(
        "-o", "--output-dir", required=True, help="Directory for output .knf files"
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=20,
        help="Number of parallel workers (default: 20)",
    )
    args = parser.parse_args()

    try:
        convertmax2knf(
            args.wcnf_dir, args.csv, args.output_dir, args.jobs, args.instance_list
        )
    except KeyError as error:
        parser.error(f"Missing CSV column: {error}")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
