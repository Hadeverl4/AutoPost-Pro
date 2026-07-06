from threading import Event


BATCH_STOP_EVENT = Event()


def request_stop():
    BATCH_STOP_EVENT.set()


def clear_stop():
    BATCH_STOP_EVENT.clear()


def is_stop_requested() -> bool:
    return BATCH_STOP_EVENT.is_set()


class BatchStoppedError(Exception):
    pass
