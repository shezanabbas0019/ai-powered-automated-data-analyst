from rq import SimpleWorker
from rq.timeouts import TimerDeathPenalty

from redis_connection import (
    redis_connection,
    dataset_queue
)


class WindowsWorker(SimpleWorker):
    death_penalty_class = TimerDeathPenalty


if __name__ == "__main__":

    worker = WindowsWorker(
        [dataset_queue],
        connection=redis_connection
    )

    print("Dataset processing worker started")

    worker.work()