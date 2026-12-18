"""Present the runner inspection results without changing the launch gate."""
from vehicle_runtime.compatibility import BUILD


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
        actions.append("Select a supported runner executable or build a reviewed ABI-1 pair (docs/BUILD.md).")
    title = {
        "unconfigured": "Not configured",
        "unavailable": "Could not read the configured profile or title",
        "unknown": f"Unsupported fingerprint (required build {BUILD})",
    }.get(game, game)
    lines.append("Detected game title build · " + title)
    if game == "unconfigured":
        actions.append("Use Bind isolated game copy to select an authorized matching title.")
    elif game == "unavailable":
        actions.append("Check the configured isolated game and profile paths.")
    elif game == "unknown":
        actions.append(f"Select the supported title build {BUILD} in an isolated runner profile.")

    if not recognized:
        startup = "Unknown · host fingerprint is unrecognized"
    elif not abi:
        startup = "ABI 0 · synchronous startup unavailable"
        actions.append("Use the documented ABI-1 runner build and pairing workflow (docs/BUILD.md).")
    else:
        startup = f"ABI {abi} · synchronous startup supported"
    lines.append("Startup ABI capability · " + startup)

    pairing = info["pairing_status"]
    pairing_text = {
        "verified": "Verified exact component set",
        "mismatch": "Missing or incompatible components",
        "not-authorized": "Not authorized for this host",
    }[pairing]
    lines.append("Component pairing · " + pairing_text)
    if pairing == "mismatch":
        lines.append("  " + ", ".join(info["missing"]))
        actions.append("Use Install / repair Vise Forge with the complete matching approved component set. "
                       "For a new local build, follow the pairing approval workflow in docs/BUILD.md.")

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
        if abi:
            actions.append(info["runtime_recovery"])
        else:
            actions.append("Build an approved ABI-1 pair first; the runner build provisions its required runtime files.")
    elif dependencies == "unavailable":
        actions.append(info["runtime_recovery"])
    if info["error"]:
        lines.append("Native add-on readiness · Blocked")
        if info["error"] != info["runtime_recovery"]:
            lines.append("Reason · " + info["error"])
        known_errors = {"No verified synchronous startup adapter for this executable",
                        "No isolated native game profile",
                        "Unknown game executable. Startup disabled",
                        info["runtime_recovery"]}
        if (not actions or (info["error"] not in known_errors and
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
        "Recovery · Add a compatible executable or choose an existing runner profile. Offline editing remains available.",
    ])
