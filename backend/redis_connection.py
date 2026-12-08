from redis import Redis
from rq import Queue

from config import REDIS_URL, QUEUE_NAME, JOB_TIMEOUT

redis_connection = Redis.from_url(
    REDIS_URL,
    socket_connect_timeout=5
)

dataset_queue = Queue(
    name=QUEUE_NAME,
    connection=redis_connection,
    default_timeout=JOB_TIMEOUT
)


def check_redis():
    return redis_connection.ping()