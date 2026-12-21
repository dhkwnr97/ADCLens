"""Standalone DAG test. Keep worker and orchestrator dependencies separate."""

import datetime
import os
import subprocess

from airflow.sdk import dag, task


@dag(schedule=None, start_date=datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC), catchup=False)
def adclens_preview():
    @task(retries=1, retry_delay=datetime.timedelta(seconds=3))
    def verify():
        subprocess.run(
            [
                os.environ["ADCLENS_WORKER"],
                os.environ["ADCLENS_PIPELINE"],
                os.environ["ADCLENS_OUTPUT"],
            ],
            check=True,
        )

    verify()


workflow = adclens_preview()
if __name__ == "__main__":
    workflow.test()
