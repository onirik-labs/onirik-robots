"""One run of the robot in a scene."""
import math

import mujoco
import numpy

from . import scene as scenes


class Sim:
    """adjust changes the model before it is compiled; only a test that compares two robots needs it."""

    def __init__(self, subject, scene=scenes.Scene(), adjust=None):
        self.subject, self.scene = subject, scene
        spec = scenes.build(subject, scene)
        if adjust:
            adjust(spec)
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        self.dt = self.model.opt.timestep
        self.base = self.model.body("base").id
        self.powered = True
        self._gain, self._bias = self.model.actuator_gainprm.copy(), self.model.actuator_biasprm.copy()
        self._tyres = {self.model.geom(f"{kind}_{side}_tread").id: f"{kind}_{side}" for kind in ("wheel", "caster_wheel") for side in ("left", "right")}

    @property
    def time(self):
        return self.data.time

    @property
    def x(self):
        """Way along x since the start of the scene."""
        return float(self.data.qpos[0]) - self.scene.start[0]

    @property
    def speed(self):
        return float(self.data.qvel[0])

    def power(self, on):
        """Off takes the motor torque away, as an open relay does. Nothing brakes then but the drag of the wheels."""
        self.powered = on
        self.model.actuator_gainprm[:] = self._gain if on else 0
        self.model.actuator_biasprm[:] = self._bias if on else 0

    def drive(self, v, turn=0.0):
        """Speed in m/s and turning rate in rad/s, to the left."""
        aside = turn * self.subject.track / 2
        self.data.ctrl[:] = (v - aside) / self.subject.wheel_radius, (v + aside) / self.subject.wheel_radius

    def step(self):
        mujoco.mj_step(self.model, self.data)

    def run(self, seconds):
        """Goes on with the same command."""
        mujoco.mj_step(self.model, self.data, nstep=round(seconds / self.dt))

    def speed_up(self, v, a=1.0, turn=0.0):
        steps = max(1, int(abs(v) / a / self.dt))
        for k in range(1, steps + 1):
            self.drive(v * k / steps, turn * k / steps)
            self.step()

    def loads(self):
        """Newtons on each tyre, along the normal of what it stands on."""
        out, force = dict.fromkeys(self._tyres.values(), 0.0), numpy.zeros(6)
        for i in range(self.data.ncon):
            contact = self.data.contact[i]
            name = self._tyres.get(contact.geom1) or self._tyres.get(contact.geom2)
            if name:
                mujoco.mj_contactForce(self.model, self.data, i, force)
                out[name] += float(force[0])
        return out

    def torque(self):
        return abs(float(self.data.actuator_force[0]))

    def pitch(self):
        """Degrees, nose down."""
        return math.degrees(math.asin(max(-1, min(1, -self._rotation(2, 0)))))

    def roll(self):
        return math.degrees(math.asin(max(-1, min(1, self._rotation(2, 1)))))

    def heading(self):
        q = self.data.qpos[3:7]
        return 2 * math.atan2(q[3], q[0])

    def _rotation(self, row, column):
        return float(self.data.xmat[self.base][3 * row + column])
