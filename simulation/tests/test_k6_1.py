"""make test-sim: revision K6.1 gives its own baseline numbers again. The numbers and tolerances are in k6_1.py."""
import k6_1
import pytest
import runner

ROWS = list(k6_1.expected())


@pytest.fixture(scope="session")
def results():
    return runner.results("K6.1", ROWS, ["as described"])


@pytest.mark.parametrize("row", ROWS, ids=lambda row: f"{row.test}: {row.key}")
def test_like_its_baseline(results, row):
    if row.tolerance is None:
        pytest.skip("how much this peak depends on the place of the strip was not measured")
    if why := runner.miss(runner.pick(results, row, "as described"), row.value, row.tolerance):
        pytest.fail(why, pytrace=False)
