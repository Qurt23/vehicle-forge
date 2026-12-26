"""First launch shares Settings' runner selection and validation."""
from vehicle_runtime import platform_support, runners


def setup(window):
    if platform_support.IS_WINDOWS:
        window.runner_dialog()
    window.prefs.setValue("setupCompleted", True)


def first_run(window):
    """Recognize valid profiles from previous installations without a new wizard."""
    if not platform_support.IS_WINDOWS:
        window.prefs.setValue("setupCompleted", True)
        return
    if window.prefs.value("setupCompleted", False, type=bool):
        return
    try:
        runners.require(window.runner_key)
        info = runners.inspect(window.runner_key, display=True)
        if runners.target_conflict(window.runner_key, info):
            raise ValueError("Selected version changed")
        from runner_setup import resources
        from project import HOME
        if (resources(HOME, layered=True) if info.get("layered_vfs") else resources(HOME))[1]:
            raise ValueError("Missing game files")
    except (OSError, ValueError, TypeError, KeyError):
        setup(window)
    else:
        window.prefs.setValue("setupCompleted", True)
