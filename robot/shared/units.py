CM_PER_FOOT = 30.48


def foot_to_cm(feet: float) -> float:
    return feet * CM_PER_FOOT


def cm_to_foot(cm: float) -> float:
    return cm / CM_PER_FOOT
