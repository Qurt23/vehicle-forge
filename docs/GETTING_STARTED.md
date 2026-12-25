# Getting started on Windows x64

**Offline editing only** means the required verified files are unavailable. Keep the original folder and its installer lock intact. Choose a [previously prepared player](RUNNER_PROFILES.md) or keep editing offline. The normal workflow never installs a runner compiler.

[Illustrated Quick Start](QUICK_START.md) · [Studio guide](WORKSPACE.md) · [Build requirements](BUILD.md)

## Installing the source preview

This candidate is unreleased. After publication download the **main** source ZIP using GitHub's **Code** button, extract it to a new local folder and double-click **Start Vehicle Forge.cmd**. Run it as your normal user. Do not copy files into Windows, change script policy or run Studio as administrator.

The launcher looks for a compatible local environment or standard Windows x64 CPython 3.12–3.15. Otherwise it verifies and extracts private Python 3.12.10 from python.org. Eight locked packages come from PyPI as needed. It verifies the downloads, imports the libraries in a child process and opens Studio. Neither a Git checkout nor an account is needed.

| Step | Download when missing | Local storage and permissions |
|---|---|---|
| Editor | 107,009,456 bytes of wheels measured for 3.12 plus about 11 MiB for private Python | On the prepared host the Python 3.12 archives and extracted files occupied about 413 MiB, excluding temporary files. Other versions differ. Per-user files. |
| Build a new player from source | Verified runner and VISE source inputs, Direct3D, Rust, locked dependencies and Microsoft tools as needed | Several GiB and possible administrator approval for Microsoft setup. See [availability](RUNNER_PROFILES.md#local-source-preparation). |
| Connect an eligible adapted runner | 16,076,139 bytes for the official VISE ZIP | Cached per user. Requires write access to the dedicated host folder and approval of the exact pairing. |
| Prepare original resources | User-supplied game data | Requires permission to process selected resources and room for generated data. [Storage options](WORKSPACE.md#workspace-location) depend on the volume. |
| Texture encoding | Included in the ZIP | 1,390,592 bytes plus a per-user verified copy. No Rust, C++ tools or Windows SDK required. |
| GTA V conversion | Included with the editor | [Supported inputs](GTA-V.md#local-reader-setup) need no .NET or external reader. |

Choose **Work offline** to open the library, import models, edit projects and save them. To play, choose the [supported installation](RUNNER_PROFILES.md) and original game files. Check the first-time tool requirements and confirm the exact pairing. Keep the original folder available.

## Runner recognized, add-ons unavailable

A runner version and a successful vehicle compilation do not establish add-on support. Open **Runner setup** and check the selected executable.

- **ABI 0** identifies the original executable. Choose **Check and prepare** if offered. The [tested original profiles](ORIGINAL_RUNNERS.md) use a verified private copy and require hardlink support on the game drive. Installing VISE alone leaves the original startup catalog unchanged.
- **Check local runner files** means the selected installation could not be verified. Expand the details to identify missing or changed files. Select a complete adapted installation before setting up VISE. Downloading VISE cannot repair the runner.
- **Activation pending** means Studio recognized an eligible adapted host. Choose **Check and prepare** to review the pairing and verify six original VISE 0.9.7 files. The optional diagnostic plugin is unnecessary.
- If an older build reports HTTP 403 while preparing a runner, retrying that download cannot convert a stock executable. The public source archive supplies no runner. For a failed VISE download on an eligible host, follow the recovery instructions below.

## Offline recovery

You can use your own previously downloaded originals. In File Explorer, create a folder named `Offline` beside **Start Vehicle Forge.cmd**. Put the original `python-3.12.10-embed-amd64.zip`, the eight matching `.whl` files and, if needed, `VISE-Runner-Bundle-0.9.7-windows-x64.zip` directly inside. Keep filenames intact. Retry setup. Studio verifies the pinned files before use and stores them locally. Missing or incorrect files still need a working connection. See the [build guide](BUILD.md) for the version locks.

The [included encoder](../compiler/prebuilt/NOTICES.md) handles images only. For game preparation, use clear resources or select your authorized startup META/XML export. Studio verifies the encoder's source fingerprint, size, SHA-256 and capabilities, then reuses it across extractions. A matching verified previous installation can also be reused. If verification fails, re-extract the original ZIP. Developers can still use **Set up vehicle compiler** with the [local build requirements](BUILD.md).

- With a full cache, start the same command file as usual. On a new offline PC missing inputs require a connection or a verified cache. The setup window offers retry. Interrupted downloads leave previous usable environments available.
- For advanced recovery, use your own original matching Python archive (`python-3.12.10-embed-amd64.zip`) under `%LOCALAPPDATA%\VehicleForge\Studio` and the eight matching wheels in its `wheels` subfolder. See `studio/windows-runtime-py312.lock` or the corresponding lock for the selected Python. The launcher checks their hashes. Never substitute arbitrary executables or loose DLLs.
- If Studio opens, choose **System** → **Check again**. Expand **Show details**. **Missing** and **Check failed** are different. Reconnect removable drives and close programs holding files before using **Retry**. Reopen Studio after repair. If a library still cannot load, check your Windows x64 runtime installation. The included image encoder needs no separate VC++ installation. The existing runner itself may require the [x64 Visual C++ runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170) to launch.
- If a VISE download fails, use **Retry download** in **Runner setup**. Only the exact [original archive](RUNNER_PROFILES.md#player-files) can populate that cache. Mixed or changed files require a separate supported folder. Never transfer local approvals between folders or accounts.
- For a failed compiler operation, use **Set up vehicle compiler** again after any required restart. If a tool was blocked by policy, keep editing and consult the administrator. The source build verifies and stages the required Direct3D runtime in the private player folder.

## Recovering an interrupted operation

An archive import creates an editable project together with its converted model. A failed conversion or save can be retried from the same input. If Windows reports a locked package, close the other installer or running session and retry. Keep personal files outside installed package folders. If a replacement stopped between renames, use [the library recovery procedure](WORKSPACE.md#package-status-and-install-review). Only the derived startup compression cache can be rebuilt automatically here. Repair a missing source or runner dependency separately.

## Manual upgrades

Close the game, launcher and Studio. Extract a new ZIP to a new folder. Open its command file. Review **Settings**, the selected workspace, project library and runner. Compatible per-user inputs are reused. Keep previous files until you have verified your projects and refreshed any [Play links](PERSISTENT_PLAY.md). Do not merge program folders, copy credentials, move your game or overwrite a working runner. Automatic updates are deferred to beta.
