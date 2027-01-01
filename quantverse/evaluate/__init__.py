"""How good are the services? Each check replays history and compares with a plain baseline."""
import json
import logging

import numpy as np
from psycopg.types.json import Jsonb

from .. import db


def interval(values: np.ndarray, groups: np.ndarray, draws: int = 1000) -> list[float]:
    """95% range for a mean, resampling whole groups (months) so nearby days are not treated as independent."""
    rng = np.random.default_rng(7)
    _, code = np.unique(groups, return_inverse=True)
    total, count = np.bincount(code, values), np.bincount(code)
    pick = rng.integers(0, len(total), (draws, len(total)))
    means = total[pick].sum(1) / count[pick].sum(1)
    return [round(float(x), 4) for x in np.percentile(means, [2.5, 97.5])]


def run(names: list[str]) -> None:
    from . import checks
    for name in names or ["options", "moves", "gaps", "risk", "volatility", "search"]:
        result = getattr(checks, name)()
        db.upsert("evaluations", [dict(service=name, result=Jsonb(result))], ("service",))
        db.execute("UPDATE evaluations SET run_at = now() WHERE service = %s", (name,))
        logging.info("%s\n%s", name, json.dumps(result, indent=2, default=str))
