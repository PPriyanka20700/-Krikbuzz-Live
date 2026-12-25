import threading
import time

match_locks = {}
prediction_windows = {}

global_lock = threading.Lock()


def get_match_lock(match_id):
    with global_lock:
        if match_id not in match_locks:
            match_locks[match_id] = threading.RLock()

        return match_locks[match_id]


def open_prediction_window(match_id, over, duration=15):
    with global_lock:
        prediction_windows[match_id] = {
            "over": over,
            "open": True,
            "expires_at": time.time() + duration
        }


def close_prediction_window(match_id):
    with global_lock:
        prediction_windows[match_id] = {
            "over": None,
            "open": False,
            "expires_at": 0
        }


def get_prediction_window(match_id):
    with global_lock:
        window = prediction_windows.get(match_id)

        if not window:
            return None

        if window["expires_at"] <= time.time():
            prediction_windows[match_id] = {
                "over": None,
                "open": False,
                "expires_at": 0
            }
            return None

        return window.copy()