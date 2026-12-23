"""Convert the ECNF files from the LS-PBO WSNO archive to decision KNF."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory


def convert(source: Path, target: Path, soft_count: int, threshold: int):
    # The archive already expands non-unit coefficients with auxiliary variables.
    # ECNF rows contain a degree, unlike WCNF, and no coefficient/literal pairs.
    with source.open() as src, target.open("w") as dst:
        header = src.readline().split()
        if len(header) != 5 or header[:2] != ["p", "wcnf"]:
            raise ValueError(f"{source}: expected the WSNO ECNF header")
        variables, rows, top = map(int, header[2:])
        if top != soft_count + 1 or not 1 <= threshold <= soft_count:
            raise ValueError(f"{source}: inconsistent bounds")
        dst.write(f"p knf {variables} {rows - soft_count + 1}\n")
        soft = []
        count = 0
        for count, line in enumerate(src, 1):
            weight, degree, *terms = map(int, line.split())
            if not terms or terms[-1] != 0:
                raise ValueError(f"{source}:{count + 1}: missing terminator")
            terms.pop()
            if not 1 <= degree <= len(terms) or any(
                not 1 <= abs(lit) <= variables for lit in terms
            ):
                raise ValueError(f"{source}:{count + 1}: invalid ECNF row")
            if weight == top:
                if degree > 1:
                    dst.write(f"k {degree} ")
                dst.write(" ".join(map(str, terms)) + " 0\n")
            elif weight == 1 and degree == 1 and len(terms) == 1:
                soft.append(terms[0])
            else:
                raise ValueError(f"{source}:{count + 1}: expected a unit soft clause")
        if count != rows or len(soft) != soft_count:
            raise ValueError(f"{source}: row or soft clause count mismatch")
        dst.write(f"k {threshold} " + " ".join(map(str, soft)) + " 0\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ecnf-dir", type=Path, required=True, help="Extracted wsno directory")
    parser.add_argument("--csv", type=Path, default=Path("data/wsno-bounds.csv"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    try:
        inputs = {}
        for source in args.ecnf_dir.rglob("*.ecnf"):
            if source.stem in inputs:
                raise ValueError(f"Duplicate input: {source.stem}")
            inputs[source.stem] = source
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with args.csv.open(encoding="utf-8-sig") as src, TemporaryDirectory(dir=args.output_dir) as tmp:
            for row in csv.DictReader(src):
                name = row["Name"]
                if name not in inputs:
                    raise ValueError(f"Missing ECNF input: {name}")
                output = args.output_dir / f"{name}-sat.knf"
                staged = Path(tmp) / output.name
                convert(inputs[name], staged, int(row["SoftUnits"]), int(row["UnsatBound"]) - 1)
                staged.replace(output)
                print(output)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(1, f"WSNO conversion failed: {error}\n")


if __name__ == "__main__":
    main()
