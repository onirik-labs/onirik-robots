# The K5 robot, frozen

`make test-sim` compares the simulation with the v0 simulation's results for revision K5 (`../k5.py`). These two files are the K5 robot it runs on,
because today's generators cannot read K5's `robot.yaml` any more (the registry now needs `/casters/pad`). Do not edit them, and do not
regenerate them from a later commit.

- `v0.xml` — the MJCF of configuration `v0`, byte for byte `simulation/generated/v0.xml` of commit 081ce3b, the last commit whose
  `hardware/robot.yaml` says `revision: K5`.
- `subject.json` — the other fields of `oniri_sim.subject.Subject` for that robot (`../runner.py` reads both).

Made on 2026-12-14 from a copy of that commit, with the repository's Python environment and no npm:

```
git archive 081ce3b hardware tools simulation pyproject.toml | tar -x -C <dir>
cd <dir> && <repo>/.venv/bin/python -I -c "
import sys; sys.path[:0] = ['.', 'tools', 'simulation']
import json, dataclasses
from oniri_sim import subject
d = dataclasses.asdict(subject.load())
open('v0.xml', 'w').write(d.pop('mjcf'))
open('subject.json', 'w').write(json.dumps(d, indent=1) + '\n')
"
```
