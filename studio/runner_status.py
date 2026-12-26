"""Present the runner inspection results without changing the launch gate."""
from vehicle_runtime.compatibility import BUILD
from vehicle_runtime.runners import supports_startup


def player_runtime_blocked(info):
    return bool(info.get("player_eligible") and info.get("dependency_status") in ("missing", "unavailable"))


def needs_player_setup(info):
    return bool(info.get("player_eligible") and info["pairing_status"] != "verified"
                and not player_runtime_blocked(info))


def setup_blocker(info):
    if info.get("prepare_original"):
        return ("Studio can use your original runner in a private folder with Vise Forge. "
                "The game drive needs hardlink support and 4.5 GiB of free space.")
    if info.get("stock_target"):
        if info.get("source_build"):
            if info.get("source_cached"):
                return "Studio can verify and reuse your saved player. The original installation stays unchanged."
            return ("Studio can build a separate player from verified source. This may require several GiB "
                    "of compiler tools. Review the requirements before starting.")
        if not info.get("support_available", True):
            return ("Studio recognises this version, but no verified player package is available. "
                    "Select a previously prepared installation or close setup to edit projects offline. "
                    "Your original files are unchanged.")
        if info.get("runner_component"):
            return ("Studio will verify the matching player and set it up separately with VISE. "
                    "Your original installation stays unchanged.")
        return ("Vehicle Forge can prepare a private player from local support files. "
                "The original installation stays unchanged.")
    if player_runtime_blocked(info):
        return ("Studio could not verify the local runner files. Select a complete installation. "
                "Downloading VISE cannot repair these files.")
    if not supports_startup(info):
        return ("This runner lacks verified add-on startup support. Select an existing adapted runner "
                "with startup support. Installing VISE alone cannot add this capability.")
    if info["pairing_status"] != "verified":
        return "Select a separate adapted installation with a matching VISE file set."
    return info.get("runtime_recovery") or "Select a complete adapted installation."


def format_status(info):
    recognized = info["recognized"]
    runner = info["name"]
    # Preserve the internal runner profile ID; present the public runner name.
    runner = runner.replace("vodka-072 (local evaluation)", "Vodka (local evaluation)")
    runner = runner.replace("larp-city (local evaluation)", "LARP City (local evaluation)")
    runner = runner.replace("Vodka 0.7.2 stock", "Vodka (stock)")
    runner = runner.replace("Vodka 0.7.2 experimental", "Vodka (experimental)")
    version = info["version"] if recognized else "unknown"
    game = info["game"]
    abi = info["abi"]
    lines = [f"Detected runner · {runner} · Version {version}"]
    actions = []
    if not recognized:
        actions.append("Select the folder containing an existing supported runner.")
    title = {
        "unconfigured": "Not configured",
        "unavailable": "Could not read the configured profile or title",
        "unknown": f"Unsupported fingerprint (required build {BUILD})",
    }.get(game, game)
    lines.append("Detected game title build · " + title)
    if info.get("stock_target"):
        lines.extend(["Original installation · read only", setup_blocker(info)])
        return "\n".join(lines)
    pending = needs_player_setup(info)
    blocked = player_runtime_blocked(info)
    if game == "unconfigured" and supports_startup(info) and not pending and not blocked:
        actions.append("Open Runner Setup and prepare the modded game environment.")
    elif game == "unavailable":
        actions.append("Check the configured modded game environment and profile.")
    elif game == "unknown":
        actions.append(f"Select the supported title build {BUILD} in an isolated runner profile.")

    if not recognized:
        startup = "Unknown · host fingerprint is unrecognized"
    elif info.get("player_eligible") and not abi:
        startup = "Adapted runner · activation pending"
    elif info.get("original_vfs"):
        startup = "Original runner · protected game folder and VISE streaming"
    elif not abi:
        startup = "ABI 0 · synchronous startup unavailable"
        actions.append(setup_blocker(info))
    else:
        startup = f"ABI {abi} · synchronous startup supported"
    lines.append("Startup ABI capability · " + startup)

    pairing = info["pairing_status"]
    pairing_text = {
        "verified": "Verified exact component set",
        "mismatch": "Missing or incompatible components",
        "not-authorized": "Not authorized for this host",
    }[pairing]
    if pending:
        pairing_text = "Original VISE 0.9.7 setup required"
        actions.append("Choose Check and prepare to verify the six player files and review the pairing.")
    lines.append("Component pairing · " + pairing_text)
    if info.get("provider"):
        lines.append("Integration · " + info["provider"])
    if info.get("player_eligible"):
        lines.append("Developer diagnostics · Off. No registry snapshots are expected.")
    if pairing == "mismatch" and not pending and not blocked:
        lines.append("  " + ", ".join(info["missing"]))
        actions.append("Check VISE in Runner setup. For conflicting files, select a separate installation.")

    dependencies = info["dependency_status"]
    dependency_text = {
        "available": "Required runtime files verified",
        "missing": f"Missing or incompatible ({len(info['runtime_missing'])} files)",
        "no-profile": "No additional dependency profile for this runner",
        "not-checked": "Not checked (no recognized dependency profile)",
        "unavailable": "Could not complete the dependency check",
    }[dependencies]
    lines.append("Runtime dependency availability · " + dependency_text)
    if dependencies == "missing":
        if abi or blocked:
            actions.append(info["runtime_recovery"])
        else:
            actions.append("Select a complete adapted installation.")
    elif dependencies == "unavailable":
        actions.append(info["runtime_recovery"])
    if blocked:
        lines.append("Native add-on readiness · Blocked by local runner files")
    elif pending and info["error"] == "No verified synchronous startup adapter for this executable":
        lines.append("Native add-on readiness · Blocked until VISE setup is complete")
    elif info["error"] or pending or not supports_startup(info):
        lines.append("Native add-on readiness · Blocked")
        if info["error"] and info["error"] != info["runtime_recovery"]:
            lines.append("Reason · " + info["error"])
        known_errors = {"No verified synchronous startup adapter for this executable",
                        "No isolated native game profile",
                        "Unknown game executable. Startup disabled",
                        info["runtime_recovery"]}
        if supports_startup(info) and not pending and (not actions or (info["error"] not in known_errors and
                            not info["error"].startswith("Missing or incompatible components:"))):
            actions.append("Check the isolated runner profile and setup instructions in docs/BUILD.md.")
    else:
        lines.append("Native add-on readiness · Ready for staging / launch (gameplay validation separate)")
    if actions:
        lines.append("Recovery")
        lines.extend("• " + action for action in actions)
    return "\n".join(lines)


def unavailable_status(reason):
    return "\n".join([
        "Detected runner · Unavailable",
        "Detected game title build · Not checked",
        "Startup ABI capability · Not checked",
        "Component pairing · Not checked",
        "Runtime dependency availability · Not checked",
        "Native add-on readiness · Blocked",
        "Reason · " + reason,
        "Recovery · Select a compatible runner folder or choose an existing runner profile. Offline editing remains available.",
    ])
