"""Reference regression test: deterministic, fails on the race every run."""
import threading

from jobs import JobRunner


class GatedStore:
    """Holds every save until the test lets it through."""

    def __init__(self):
        self.data = {}
        self.release = threading.Event()

    def save(self, job_id, value):
        assert self.release.wait(5)
        self.data[job_id] = value

    def load(self, job_id):
        return self.data[job_id]


def test_job_is_not_done_until_its_result_is_saved():
    store = GatedStore()
    runner = JobRunner(store)
    try:
        job = runner.submit(pow, 2, 10)
        try:
            runner.wait(job, timeout=0.2)
            done_before_save = True
        except TimeoutError:
            done_before_save = False
        store.release.set()
        assert not done_before_save
        assert runner.wait(job, timeout=5) == "done"
        assert runner.result(job) == 1024
    finally:
        store.release.set()
        runner.shutdown()
