"""This smoke job handles only synthetic workbook examples."""

import json
from math import isclose

from adclens import __version__
from adclens.experiment import paired, read_sheet, template


def main():
    values = {}
    for kind, expected in [("potency", 2.0), ("dar", 0.85)]:
        r = paired(read_sheet(template(kind, True), kind), kind)
        if len(r) != 1 or r[0]["n"] != 3 or not isclose(r[0]["ratio"], expected, rel_tol=1e-12):
            raise RuntimeError("workbook control failed")
        values[kind] = r[0]["ratio"]
    print(json.dumps(dict(version=__version__, **values)))


if __name__ == "__main__":
    main()
