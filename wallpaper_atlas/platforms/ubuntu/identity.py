import ctypes
import logging


def set_process_name():
    pr_set_name = 15
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(pr_set_name, b"atlas-of-images", 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_NAME failed")
    except (AttributeError, OSError):
        logging.getLogger(__name__).debug("Cannot set Linux process name", exc_info=True)
