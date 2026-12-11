"""Uncertainty of the volume change between consecutive epochs.

Each epoch is closed three ways on all 130 epochs: our closing, a flat fan on
the same openings (``closing_uncertainty.csv``) and MeshFix
(``meshfix_volumes.csv``). For each epoch-to-epoch change ("b" epochs left
out), the change is computed with each closing, both epochs being closed by
the same method, so that an error shared by the two epochs cancels. The
spread of the three changes is the uncertainty of that change; a change is
resolved when it is larger than its spread and all three closings agree on
its sign.

Also prints the median volume removed, over all changes and over the
decreases only, to compare with the 2-4 % per mm of edge displacement.
Writes ``diagnostics/change_uncertainty.csv``.

Usage: python abstract/scripts/change_uncertainty.py
"""

import csv
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parents[1] / "diagnostics"


def main():
    vol = {}
    with (DIAG / "closing_uncertainty.csv").open() as f:
        for r in csv.DictReader(f):
            v = float(r["volume_cm3"])
            vol[r["specimen"], r["epoch"]] = {"ours": v, "fan": v * (1 - float(r["wedge_%"]) / 100)}
    with (DIAG / "meshfix_volumes.csv").open() as f:
        for r in csv.DictReader(f):
            vol[r["specimen"], r["epoch"]]["meshfix"] = float(r["volume_meshfix_cm3"])

    by_spc = {}
    for spc, epoch in vol:
        if not epoch.endswith("b"):
            by_spc.setdefault(spc, []).append(epoch)
    rows = []
    for spc, epochs in sorted(by_spc.items()):
        epochs.sort()
        for e0, e1 in zip(epochs, epochs[1:]):
            a, b = vol[spc, e0], vol[spc, e1]
            ch = {m: (b[m] - a[m]) / a[m] * 100 for m in ("ours", "fan", "meshfix")}
            spread = max(ch.values()) - min(ch.values())
            same_sign = len({np.sign(c) for c in ch.values()}) == 1
            rows.append({"specimen": spc, "epoch_from": e0, "epoch_to": e1,
                         **{f"change_{m}_%": f"{c:.2f}" for m, c in ch.items()},
                         "spread_%": f"{spread:.2f}",
                         "resolved": abs(ch["ours"]) > spread and same_sign})
    with (DIAG / "change_uncertainty.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    ours = np.array([float(r["change_ours_%"]) for r in rows])
    spread = np.array([float(r["spread_%"]) for r in rows])
    removed = -ours[ours < 0]
    print(f"changes={len(rows)}  decreases={len(removed)}  increases={(ours > 0).sum()}")
    print(f"median removed: all changes {np.median(-ours):.1f}%  decreases only {np.median(removed):.1f}% "
          f"(range {removed.min():.1f}-{removed.max():.1f}%)")
    for t in (2, 3, 4):
        print(f"  decreases <= {t}%: {(removed <= t).sum()}")
    print(f"spread of the change between closings: median {np.median(spread):.2f}%  "
          f"95th pct {np.percentile(spread, 95):.2f}%  max {spread.max():.2f}%")
    res = np.array([r["resolved"] for r in rows])
    print(f"resolved: {res.sum()}  unresolved: {(~res).sum()}")
    inc = ours > 0
    print(f"increases resolved (all three closings increase, above spread): {(res & inc).sum()} of {inc.sum()}")
    for r in rows:
        if float(r["change_ours_%"]) > 0:
            print(f"  {r['specimen']} {r['epoch_from']}->{r['epoch_to']}  ours {r['change_ours_%']:>6}  "
                  f"fan {r['change_fan_%']:>6}  MeshFix {r['change_meshfix_%']:>6}  spread {r['spread_%']:>5}  "
                  f"{'resolved' if r['resolved'] else 'within uncertainty'}")
    print(f"within +/-3.4% (old criterion): {(np.abs(ours) < 3.4).sum()}")


if __name__ == "__main__":
    main()
