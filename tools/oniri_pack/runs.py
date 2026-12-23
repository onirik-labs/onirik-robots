"""Run what a pack needs for both robots, two at a time, and take what is already known from the cache."""
import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from oniri_sim import catalog, subject

from . import shape

WORKERS = int(os.environ.get("SIM_JOBS", 2))  # more than two need a lot of memory


def subjects(robots):
    return [subject.build(robot.data, robot.cfg) for robot in robots]


def shapes(robots, cache, say):
    """The 3D model of each robot. One after the other, in a process of its own that gives its memory back."""
    for robot in robots:
        if shape.cached(robot, cache) is None:
            with _pool(1) as pool:
                _timed(say, "3D model", pool.submit(shape.make, robot, cache).result)
    return [shape.cached(robot, cache) for robot in robots]


def names(one, fast):
    """Without pictures and films if it has to be fast. The films come first, because they take longest."""
    media = [] if fast else list(catalog.media(one))
    return sorted(media, key=lambda name: not name.startswith("film ")) + list(catalog.numbers(one))


def results(robots, fast, cache, say):
    """For each robot: the name of a test to its numbers, or to the files of a picture or film."""
    ones = subjects(robots)
    jobs = {catalog.key(one, name): (one, name) for one in ones for name in names(one, fast)}  # both robots may be the same for the simulation
    missing = {key: job for key, job in jobs.items() if catalog.cached(*job, cache) is None}
    say(f"{len(jobs)} results, {len(jobs) - len(missing)} of them known from before")
    if missing:
        with _pool(WORKERS) as pool:
            running = {pool.submit(_run, *job, cache): job[1] for job in missing.values()}
            for done, job in enumerate(as_completed(running), 1):
                say(f"  {done}/{len(missing)}  {running[job]}  {job.result():.1f} s")
    return [{name: catalog.cached(one, name, cache) for name in names(one, fast)} for one in ones]


def _run(one, name, cache):
    start = time.monotonic()
    catalog.run(one, name, cache)
    return time.monotonic() - start


def _pool(workers):
    # A forked copy of a process that has used the graphics card cannot use it
    return ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))


def _timed(say, what, work):
    start = time.monotonic()
    work()
    say(f"  {what}  {time.monotonic() - start:.1f} s")
