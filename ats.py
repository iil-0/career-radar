"""Career Radar ATS arithmetic. Classification/visibility are evidence inputs, not scores."""
from decimal import Decimal, ROUND_HALF_UP

WEIGHT = {'must': 3, 'nice': 1, 'gate': 0, 'implicit': 0}


def estimate(eligibility, rows):
    if eligibility != 'eligible' or rows is None:
        return None
    earned = total = 0
    for category, visible in rows:
        if category not in WEIGHT or type(visible) is not bool:
            raise ValueError('Expected a known class and a boolean visibility result per distinct requirement')
        weight = WEIGHT[category]
        total += weight
        if visible:
            earned += weight
    return int((Decimal(earned)*100/total).quantize(Decimal(1),rounding=ROUND_HALF_UP)) if total else None
