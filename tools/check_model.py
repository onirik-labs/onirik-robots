"""make check-model: load the generated models in MuJoCo and compare them with the v0 simulation of revision K5, moved by hand to revision K6.1.

A miss is a port error or a changed robot. Find the cause; do not move a prediction or a tolerance to make it pass."""
import json
import math
import sys
from dataclasses import dataclass

import mujoco
import numpy
from gen_mjcf import OUT

SETTLE_S = 2.0
START_M = 0.002  # it starts this far above the floor

BASE_KG = 35.235  # K5 34.488; K6 34.497; K6.1 35.2062; with the printed lidar plate (64.5 x 70 x 5 mm of PETG at 1270 kg/m3, 0.0287 kg) predicted 35.2349
MODULE_KG = {}  # module to the mass that it adds, worked out by hand
# K6 0.662; K6.1 0.6481; the lidar plate, 618 mm ahead of the caster contact on a 443 mm wheelbase, predicted 0.6487. The battery at the back:
# 4.13 kg by -360 mm, computer 0.66 by 50, switch 0.66 by 400, adapters 0.8 by 225, over 35.235 kg and 405 mm: predicted 0.6487 - 0.0708
DRIVE_SHARE = 0.5779
CENTRE_HEIGHT_MM = 215.29  # K6 229.5; K6.1 215.30; the lidar plate low at 183.5 mm and the lidar 5 mm higher on it: predicted 215.29


@dataclass(frozen=True)
class Result:
    config: str
    quantity: str
    unit: str
    measured: float
    predicted: float
    tolerance: float

    @property
    def ok(self):
        return abs(self.measured - self.predicted) <= self.tolerance

    def __str__(self):
        digits = 9 if self.tolerance < 1e-4 else 4
        return (f"{self.config:14} {self.quantity:28} {self.measured:>12.{digits}f}  predicted {self.predicted:g} "
                f"+-{self.tolerance:g} {self.unit:3} {'ok' if self.ok else 'MISS'}")  # fmt: skip


def standing(mjcf):
    """Mass from the floor contacts, drive share and height of the centre of mass, after two seconds on a flat floor.

    The same steps as static() in the v0 simulation, which gave the predictions."""
    spec = mujoco.MjSpec.from_string(mjcf)
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[30, 30, 0.1])
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    axle, pivot = data.body("wheel_left").xpos[0], data.body("caster_swivel_left").xpos[0]
    data.qpos[2] += START_M
    for _ in range(round(SETTLE_S / model.opt.timestep)):
        mujoco.mj_step(model, data)
    force, weight = numpy.zeros(6), 0.0
    for i in range(data.ncon):
        mujoco.mj_contactForce(model, data, i, force)
        weight += force[0]
    x, _, height = data.body("base").subtree_com
    # The casters carry their load at the pivots: the contact point moves around the pivot as they swivel
    return weight / -model.opt.gravity[2], (x - data.qpos[0] - pivot) / (axle - pivot), height * 1000


def mass_and_centre(text):
    """Of an MJCF or a URDF file, as placed in the file."""
    spec = mujoco.MjSpec.from_string(text)
    spec.compiler.fusestatic = False  # for a URDF, MuJoCo welds the base to the world by default and drops its mass
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    # Body 1 is the root under the world: base in the MJCF, base_link in the URDF
    return float(sum(model.body_mass)), data.body(1).subtree_com.copy()


def check(files):
    """Results for the models in files, a mapping from file name to text."""
    results = []
    for entry in json.loads(files["index.json"])["configs"]:
        config, (mjcf, urdf) = entry["id"], (files[entry["files"][kind]] for kind in ("mjcf", "urdf"))
        mass, share, height = standing(mjcf)
        _, *modules = config.split("-")
        results.append(Result(config, "mass", "kg", mass, round(BASE_KG + sum(MODULE_KG[m] for m in modules), 3), 0.001))
        if not modules:
            results.append(Result(config, "drive share", "", share, DRIVE_SHARE, 0.002))
            results.append(Result(config, "centre of mass height", "mm", height, CENTRE_HEIGHT_MM, 0.5))
        (mass_m, centre_m), (mass_u, centre_u) = mass_and_centre(mjcf), mass_and_centre(urdf)
        results.append(Result(config, "URDF - MJCF mass", "kg", mass_u - mass_m, 0, 1e-6))
        results.append(Result(config, "URDF - MJCF centre of mass", "m", math.dist(centre_u, centre_m), 0, 1e-6))
    return results


def main():
    if not (OUT / "index.json").exists():
        print(f"there are no models in {OUT}; run make gen-models first", file=sys.stderr)
        return 1
    results = check({path.name: path.read_text() for path in OUT.iterdir() if path.is_file()})
    print(f"MuJoCo {mujoco.__version__}")
    print("\n".join(map(str, results)))
    missed = sum(not result.ok for result in results)
    print(f"{len(results) - missed} of {len(results)} predictions hold")
    return 1 if missed or not results else 0


if __name__ == "__main__":
    sys.exit(main())
