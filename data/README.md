# Experiment data

## Archived results

The CSVs under [csv/](csv/) reproduce the totals in
[Table 1](https://www.ijcai.org/proceedings/2026/0251.pdf#page=7).
The archived CardSAT-LS result is 557 of 814 instances and a PAR-2 of
2369.06 seconds.

The main lists exclude 82 SAT25 instances reported UNSAT by at least one
solver. Figure 3 uses [all 273 SAT25 instances](csv/SAT25/satvbs-all.txt)
and 896 instances overall.

## Preparing new runs

- **MaxSAT24.** Use the [368-instance list](csv/MaxSAT24/satvbs.txt)
  and the `cost` column. The old `SoftUnits` filter skips 36 listed
  instances. The WCNF-to-KNF tool is adapted from
  [LiteralSorting](https://github.com/jreeves3/LiteralSorting/tree/a3ce119328d15edbeab1597f77f59e094e129c1e/maxSAT_to_KNF).
- **WSNO.** Use the [ECNF converter](../script/WSNO_to_KNF.py) for new
  inputs. The legacy WECNF-to-WCNF path reads degrees and coefficients as
  literals, changing the hard constraints.
