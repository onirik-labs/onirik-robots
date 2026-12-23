"""make test-sim: the same numbers as the v0 simulation for revision K5, on the K5 robot (k5/). The numbers and tolerances are in k5.py."""
import k5
import pytest
import runner

ROWS = [*k5.expected(), *k5.seen()]


@pytest.fixture(scope="session")
def results():
    return runner.results("K5", ROWS, runner.MODES)


@pytest.mark.parametrize("mode", runner.MODES)
@pytest.mark.parametrize("row", ROWS, ids=lambda row: f"{row.test}: {row.key}")
def test_like_the_v0_simulation(results, row, mode):
    tolerance = row.same if mode == "same shapes" else row.described
    if tolerance is None:
        pytest.skip("how much this peak depends on the place of the strip was not measured")
    if why := runner.miss(runner.pick(results, row, mode), row.value, tolerance):
        pytest.fail(why, pytrace=False)
