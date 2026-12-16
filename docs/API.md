# Developer interfaces

The Developer Preview exposes a local project format and an internal worker protocol. The protocol is version-specific. Do not serve it over the network or run jobs from untrusted sources.

## Example project

Start from [Kestrel](../examples/kestrel/kestrel.vehicle). Schema 1 uses a source path relative to the project file. Resolve that path before passing the project to the worker. Use a distinct lower-case model identifier, a display name and a three-part version. The template is inherited locally. See studio/project.py for validation and studio/package_security.py for exchange limits.

## Source validation from Python

Run in the repository root with the documented dependencies installed.

~~~python
import sys, json
from pathlib import Path
sys.path.insert(0, "studio")
import project

path = Path("examples/kestrel/kestrel.vehicle").resolve()
data = json.loads(path.read_text(encoding="utf-8"))
data["source"] = str(path.parent / data["source"])
candidate, rows = project.validate_with_output(data, source_only=True)
print(candidate["model"], len(rows))
~~~

The source check does not authorize compilation. A configured stock index is still checked when available. Full project validation requires the local reference setup. Treat validation errors as blocking for the requested stage.

## Worker contract

Each job needs a new, application-owned work directory containing job.json. Invoke VehicleForge.exe with --worker followed by the absolute directory path. Set action to validate, compile or install and data to the resolved project object. The optional runner field selects the local profile. Build events appear in build.log. Stage messages begin with @@stage. Exit code 0 means the requested action succeeded. A local installation alone does not confirm startup or gameplay. The commit marker starts the non-cancellable library transaction. Never interrupt a commit or publish developer.log without reviewing local paths.
