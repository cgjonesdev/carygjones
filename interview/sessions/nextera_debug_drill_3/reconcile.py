# Reconcile legacy vs modern ledgers
from collections import *

from typing import Dict, List, Tuple

Row = Tuple[str, int]

def reconcile_ledgers(legacy: List[Row], modern: List[Row]) -> List[str]:

    dleg = dict(legacy)
    dmod = dict(modern)

    result = []

    for txn, amt in legacy:
        if amt != dmod.get(txn):
            result.append(txn)
    for txn, amt in modern:
        if txn in dleg:
            continue
        result.append(txn)

    return result
