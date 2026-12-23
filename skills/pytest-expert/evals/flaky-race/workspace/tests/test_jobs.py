import pytest

from jobs import JobRunner, NotDone


@pytest.fixture
def runner():
    r = JobRunner()
    yield r
    r.shutdown()


def test_result_after_done(runner):
    job = runner.submit(pow, 2, 10)
    assert runner.wait(job, timeout=5) == "done"
    assert runner.result(job) == 1024


def test_failed_job_reraises(runner):
    job = runner.submit(int, "not a number")
    assert runner.wait(job, timeout=5) == "failed"
    with pytest.raises(ValueError, match="not a number"):
        runner.result(job)


def test_unfinished_job_has_no_result(runner):
    gate = __import__("threading").Event()
    job = runner.submit(gate.wait)
    with pytest.raises(NotDone):
        runner.result(job)
    gate.set()
    assert runner.wait(job, timeout=5) == "done"


def test_wait_times_out(runner):
    gate = __import__("threading").Event()
    job = runner.submit(gate.wait)
    with pytest.raises(TimeoutError):
        runner.wait(job, timeout=0.01)
    gate.set()
