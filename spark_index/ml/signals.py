"""Ordered model inputs. The final path-order column is only for breaking ties."""
RAW = ("path", "stem", "character", "body", "symbols", "prior")
FEATURES = (*RAW, "fusion", "popularity", *("rank_" + name for name in RAW))


def inputs(matrix):
    if matrix.ndim != 2 or matrix.shape[1] != len(FEATURES) + 1:
        raise ValueError("expected feature columns followed by path order")
    return matrix[:, :-1]


def ceiling(rows):
    """Macro recall if all retrieved positives could be ranked first."""
    n = len(rows)
    if not n:
        raise ValueError("no eligible queries")
    return dict(queries=n, zero_hits=sum(r["candidates"] == 0 for r in rows),
                recall=sum(r["candidates"]/r["targets"] for r in rows)/n,
                oracle_recall5=sum(min(5,r["candidates"])/r["targets"] for r in rows)/n)
