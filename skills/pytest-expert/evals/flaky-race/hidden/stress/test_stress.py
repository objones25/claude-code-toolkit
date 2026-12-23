"""Hidden stress test: a result must be loadable the moment a job reports done."""
from jobs import JobRunner, ResultStore


def test_result_ready_when_done():
    runner = JobRunner(ResultStore(sync_chance=1.0, sync_s=0.005), workers=8)
    try:
        jobs = [runner.submit(pow, 2, n) for n in range(40)]
        for n, job in enumerate(jobs):
            assert runner.wait(job, timeout=10) == "done"
            assert runner.result(job) == 2**n
    finally:
        runner.shutdown()
