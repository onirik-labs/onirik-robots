"""What the results mean: the numbers of the page, the table of loads, and the limits that follow from them.

A limit is never typed in: each one says the rule and the numbers it comes from. They say what a simulated robot can do, not what is allowed:
the rules for driving are in hardware/assembly/wiring.yaml, and the page shows those first."""
import math

from oniri_sim import catalog, driving, pictures, sensing, warehouse

G = 9.81
UNKNOWN = "not known yet"
ROLL_ON = 1.0  # metres: near people it should not roll on farther than this when the power fails
SCALE = 100  # percent of a share
RANGE = "range"  # instead of a unit: the value moves so much by itself that a difference says nothing
SPACE = "\u00a0"  # a number and its unit stay on one line


def num(value, digits=1, unit=""):
    """A value for the page. What is missing, or never happens, is not a number."""
    if value is None or not math.isfinite(value):
        return UNKNOWN
    text = f"{value:,.{digits}f}"
    if float(text.replace(",", "")) == 0:
        text = text.lstrip("-")
    return f"{text}{SPACE}{unit}" if unit else text


def yes(value):
    return "yes" if value else "no"


def _peak(result):
    """One sample in a simulation that is very sensitive to the place of the strip, so the range is the honest number."""
    return f"{num(result['peak_low_n'], 0)} to {num(result['peak_high_n'], 0, 'N')}"


def numbers(sums, results):
    """(group, label, text, value) in the order of the page. value is for the difference between two robots; None if there is none."""
    r = results
    out = [
        ("Weight", "Mass", "kg", 1, sums["mass_kg"]),
        ("Weight", "On the drive wheels", "%", 1, SCALE * r["standing"]["drive_share"]),
        ("Weight", "Height of the centre of mass", "mm", 0, r["standing"]["centre_height_mm"]),
        ("Weight", "Starts to tip forward at", "m/s²", 2, r["standing"]["tips_forward"]),
        ("Weight", "Starts to tip backward at", "m/s²", 2, r["standing"]["tips_backward"]),
        ("Weight", "Starts to tip to the side at", "m/s²", 2, r["standing"]["tips_sideways"]),
    ]
    for v in catalog.STOPS:
        group = f"Stopping from {v} m/s"
        out += [
            (group, "Braking at 1 m/s²", "m", 2, r[f"brake 1 from {v}"]["distance_m"]),
            (group, "Braking at 2 m/s²", "m", 2, r[f"brake 2 from {v}"]["distance_m"]),
            (group, "Hard stop, with all the torque", "m", 2, r[f"hard stop from {v}"]["distance_m"]),
            (group, "Power cut: it rolls on", "m", 2, r[f"power cut from {v}"]["distance_m"] if r[f"power cut from {v}"]["stopped"] else None),
            (group, "Lowest load on the casters in a hard stop", "N", 0, r[f"hard stop from {v}"]["casters_n"]),
        ]
    out += [
        ("Ramp of 5 %", "Torque per wheel to stand still", "N m", 1, r["ramp"]["hold_nm"]),
        ("Ramp of 5 %", "Highest torque per wheel to climb", "N m", 1, r["ramp"]["climb_peak_nm"]),
        ("Ramp of 5 %", "Without power it rolls back in 3 s", "m", 2, r["ramp without power"]["rolled_m"]),
        ("Turning", "Sweeps a circle with a radius of", "mm", 0, 1000 * (warehouse.AISLES["3.0 m"][1] / 2 - r["aisle 3.0 m"]["turn_room_m"])),
        ("Turning", "Lowest load on a drive wheel, 1 m/s and 1.5 rad/s", "N", 0, r["arc"]["lowest_wheel_n"]),
    ]
    rows = [(group, label, num(value, digits, unit), value if value is None or math.isfinite(value) else None, unit, digits) for group, label, unit, digits, value in out]
    for mm in catalog.STRIPS:
        rows.append((f"Strip {mm} mm high", "Crosses it at 0.05 m/s", yes(r[f"crawl {mm}"]["crossed"]), None, "", 0))
        for v in catalog.SPEEDS:
            one = r[f"strip {mm} at {v}"]
            rows.append((f"Strip {mm} mm high", f"Crosses it at {v} m/s", yes(one["crossed"]), None, "", 0))
            rows.append((f"Strip {mm} mm high", f"Highest load on a wheel at {v} m/s", _peak(one), None, RANGE, 0))
    return rows


def difference(today, changed, unit, digits):
    if today is None or changed is None:
        return ""
    step = round(changed, digits) - round(today, digits)
    return "same" if abs(step) < 10**-digits / 2 else f"{step:+,.{digits}f}{SPACE if unit else ''}{unit}".replace("-", "−")


# ---- loads

LOAD_HEAD = ("Load on top", "Torque limit", "Total mass", "Tips forward at", "Casters in a hard stop", "20 mm strip, 0.2 m/s", "10 / 15 / 20 mm, 0.05 m/s")
PLACE_HEAD = (f"{catalog.PLACED} kg", "On the drive wheels", "Tips forward at", "Casters in a hard stop", "Hard stop from 1 m/s", "20 mm strip, 0.2 m/s")


def loads(subject, results):
    rows = []
    for kg in catalog.LOADS:
        for torque in catalog.torques(subject):
            one = results[f"load {kg} at {torque:g}"]
            rows.append((f"{kg} kg", f"{torque:g} N m", num(one["mass_kg"], 1, "kg"), num(one["tips_forward"], 2, "m/s²"), _lowest(one["casters_hard_stop_n"]),
                         yes(one["strip_20_slow"]), " / ".join(yes(one[f"crawl_{mm}"]) for mm in catalog.STRIPS)))  # fmt: skip
    return rows


def places(results):
    rows = []
    for place in driving.PLACES:
        one = results[f"place {place}"]
        rows.append((place.capitalize(), num(SCALE * one["drive_share"], 0, "%"), num(one["tips_forward"], 2, "m/s²"), _lowest(one["casters_hard_stop_n"]),
                     num(one["hard_stop_m"], 2, "m"), yes(one["strip_20_slow"])))  # fmt: skip
    return rows


def _lowest(newtons):
    return num(newtons, 0, "N") if newtons > 0 else "0 N: they leave the floor"


# ---- limits


def limits(subject, results):
    """(title, text) for each limit."""
    return [_speed(results), _stop(results), _load(subject, results), _steps(subject, results), _ramp(results), _aisles(results), _blind(results)]


def _speed(r):
    far = {v: r[f"power cut from {v}"]["distance_m"] if r[f"power cut from {v}"]["stopped"] else math.inf for v in catalog.STOPS}
    good = [v for v in catalog.STOPS if far[v] <= ROLL_ON]
    said = " ".join(f"From {v} m/s it rolls on {num(far[v], 2, 'm')}." if math.isfinite(far[v]) else f"From {v} m/s it still rolls after 20 s." for v in catalog.STOPS)
    title = f"Without power it rolls on less than {ROLL_ON:g} m up to {good[-1]} m/s" if good else f"Without power it rolls on more than {ROLL_ON:g} m at every tested speed"
    return title, f"When the power fails, nothing brakes it. {said} The rule for a place with people: at most {ROLL_ON:g} m."


def _stop(r):
    """With the empty robot: a load makes the motors brake it more slowly."""
    fast = max(catalog.STOPS)
    hard, stands = r[f"hard stop from {fast}"], r["standing"]
    if hard["casters_n"] > 0:
        return "A hard stop does not tip it", f"From {fast} m/s it stands after {num(hard['distance_m'], 2, 'm')}, and the casters keep at least {num(hard['casters_n'], 0, 'N')}. It would tip forward at {num(stands['tips_forward'], 1, 'm/s²')}."
    return "A hard stop lifts the casters", f"At the full torque of the motors the casters leave the floor, and it leans forward by {num(hard['pitch_deg'], 1)}°. Limit the braking to less than {num(stands['tips_forward'], 1, 'm/s²')}."


def _own(subject, r, kg):
    return r[f"load {kg} at {subject.torque_limit:g}"]


def most(subject, r):
    """The highest tested load that it still carries well, and what goes wrong with the next one. Every lighter load has to be good too."""
    good = 0
    for kg in catalog.LOADS:
        one = _own(subject, r, kg)
        if not one["strip_20_slow"]:
            return good, f"With {kg} kg it does not get over that strip."
        if one["casters_brake_n"] <= 0:
            return good, f"With {kg} kg that braking lifts the casters."
        good = kg
    return good, f"More than {good} kg was not tested."


def _load(subject, r):
    kg, why = most(subject, r)
    rule = "The rule: it crosses a strip of 20 mm at 0.2 m/s, and the casters stay on the floor when it brakes at 1 m/s²."
    carry = f"What the frame and the wheels can carry is {UNKNOWN}."
    if not kg:
        return f"It does not carry {catalog.LOADS[0]} kg on top well", f"{rule} {why} {carry}"
    return f"It carries at most {kg} kg on top", f"{rule} With {kg} kg at least {num(_own(subject, r, kg)['casters_brake_n'], 0, 'N')} stays on the casters. {why} {carry}"


def _highest(crossed):
    """The highest strip that it crosses, if it crosses every lower one too. crossed: millimetres to yes or no."""
    good = 0
    for mm in catalog.STRIPS:
        if not crossed[mm]:
            break
        good = mm
    return f"{good} mm" if good else f"less than {catalog.STRIPS[0]} mm"


def _steps(subject, r):
    empty = _highest({mm: r[f"crawl {mm}"]["crossed"] for mm in catalog.STRIPS})
    heavy = {kg: _highest({mm: _own(subject, r, kg)[f"crawl_{mm}"] for mm in catalog.STRIPS}) for kg in catalog.LOADS}
    kg = most(subject, r)[0]
    title = f"From a crawl it crosses {empty} when empty" + (f", {heavy[kg]} with {kg} kg" if kg else "")
    return title, f"At 0.05 m/s only the torque of the motors helps. That it gets over a step does not mean that the wheels and the frame last. With a load on top: {', '.join(f'{k} kg {mm}' for k, mm in heavy.items())}. The highest tested strip is {catalog.STRIPS[-1]} mm."


def _ramp(r):
    back = r["ramp without power"]["rolled_m"]
    if back < 0.01:
        return "It stays on a ramp of 5 % without power", "It did not move in 3 s."
    return "Never leave it on a ramp without power", f"It has no brake that holds. On a ramp of 5 % it rolls back {num(back, 2, 'm')} in 3 s."


def _aisles(r):
    room = {name: r[f"aisle {name}"]["turn_room_m"] for name in warehouse.AISLES}
    fits = all(v > 0 for v in room.values())
    title = "It can turn around in both aisles" if fits else "It cannot turn around in every aisle"
    return title, " ".join(f"{name} wide: {num(1000 * v, 0, 'mm')} left on each side." if v > 0 else f"{name} wide: {num(-1000 * v, 0, 'mm')} too little on each side." for name, v in room.items())


def _blind(r):
    seen = all(r[f"aisle {name}"]["bare_pallet_seen"] for name in warehouse.AISLES)
    over = num(r["aisle 3.0 m"]["over_pallet_mm"], 0, "mm")
    if seen:
        return "The lidar sees an empty pallet", f"Its plane is {num(1000 * r['lidar']['plane_m'], 0, 'mm')} above the floor."
    return "The lidar does not see an empty pallet", f"It looks {over} above it. The camera has to find low things, and it gives no reliable distance closer than {sensing.DEPTH_MIN} m."


# ---- sensors


def lidar(results):
    out = [
        ("Scan plane above the floor", num(1000 * results["lidar"]["plane_m"], 0, "mm")),
        ("Free field of view", num(results["lidar"]["field_deg"], 0, "degrees")),
    ]
    for name in warehouse.AISLES:
        one, run = results[f"aisle {name}"], results[f"run {name}"]
        out += [
            (f"Aisle {name}: empty pallet", f"seen at {num(one['bare_pallet_m'], 2, 'm')}" if one["bare_pallet_seen"] else "not seen"),
            (f"Aisle {name}: loaded pallet", f"seen at {num(one['loaded_pallet_m'], 2, 'm')}" if one["loaded_pallet_m"] else "not seen"),
            (f"Aisle {name}: stops in front of the loaded pallet, distance left", num(run["gap_m"], 2, "m")),
        ]
    return out


SEEN_HEAD = ("Distance", "Thing", "Camera", "Lidar")


def seen(results):
    rows = []
    for name in sensing.DISTANCES:
        one = results[f"obstacles {name}"]
        for label, key, at in (("Person", "person", one["person_m"]), ("Tips of the forks", "forks", one["forks_m"]), ("Body of the pallet jack", "jack", None)):
            thing = one[key]
            camera = "not in the picture" if not thing["camera_pixels"] else "too close for a distance" if thing["camera_m"] is None else f"{num(thing['camera_m'], 2, 'm')}"
            rows.append((f"{num(at, 2, 'm')}" if at else "behind its forks", label, camera, num(thing["lidar_m"], 2, "m") if thing["lidar_hits"] else "not seen"))
    return rows


VIEW_HEAD = ("Lens above the floor", "Tilt down", "Sees the floor from", "Above the horizon")


def views(results):
    """(name of its picture, row)"""
    out = []
    for height in pictures.HEIGHTS:
        for tilt in pictures.TILTS:
            one = results[f"view {height:.2f} {tilt}"]
            out.append((f"camera {height:.2f} {tilt}", (num(1000 * one["height_m"], 0, "mm"), f"{tilt}°", num(one["floor_from_m"], 2, "m"), num(SCALE * one["above_horizon"], 0, "%"))))
    return out


# ---- parts


def budget(robot):
    """(part, kilograms, how sure we are) of one robot, the heaviest first."""
    from oniri_gen.robot import TBD

    words = {"design": "our design", "datasheet": "datasheet", "listing": "shop page", "estimate": "estimate", "measured": "measured", TBD: UNKNOWN}
    return sorted(((p.id, p.name, p.mass_kg, words[p.mass_status]) for p in robot.parts), key=lambda row: -row[2])


def bought(robot):
    """Row id to (part, quantity, price of the line or None)."""
    modules = ("base", *robot.cfg.modules)
    return {row.id: (row.part, row.qty, row.line_eur) for row in robot.rows if row.module in modules}
