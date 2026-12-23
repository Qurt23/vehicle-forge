"""Use the same eligibility check and action as System / Runtimes."""
from tools import reader_policy


def ensure_reader(ui):
    try:
        if reader_policy.included():
            return True
    except (ImportError, OSError):
        pass
    from system_page import FeatureSetup
    FeatureSetup(ui, "reader").exec()
    return False
