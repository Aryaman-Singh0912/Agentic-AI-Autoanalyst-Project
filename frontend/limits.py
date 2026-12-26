"""Usage limits for the public demo: a small limit per visitor, plus a daily cap for everyone together.

They only switch on when the setting AUTOANALYST_PUBLIC is "1" (set it in the hosting settings).
On your own computer and in the benchmark nothing is limited.

How a visitor is recognised: by the address the request came from (read from the request headers).
Only a scrambled version of it is kept, in the server's memory, and it is thrown away at the end of the day.
If the host does not provide an address, the visitor is recognised by their browser session instead.

Everything lives in memory, so it also resets whenever the app restarts, which is fine for a small demo.
"""
import datetime
import hashlib
import os
import threading
import uuid

import streamlit as st

DAILY_DEFAULTS = {"analysis": 20, "followup": 60}              # everyone together, per day
VISITOR_DEFAULTS = {"analysis": 3, "followup": 10}             # one visitor, per day
DAILY_SETTINGS = {"analysis": "DAILY_RUN_LIMIT", "followup": "DAILY_FOLLOWUP_LIMIT"}
VISITOR_SETTINGS = {"analysis": "PER_VISITOR_RUN_LIMIT", "followup": "PER_VISITOR_FOLLOWUP_LIMIT"}
WHAT = {"analysis": "analyses", "followup": "follow-up questions"}


@st.cache_resource                                              # created once per server, shared by every visitor
def _state():
    return {"lock": threading.Lock(), "day": None,
            "everyone": {"analysis": 0, "followup": 0}, "visitors": {}}


def enabled():                                                  # read fresh each time, because settings arrive after start-up
    return os.environ.get("AUTOANALYST_PUBLIC") == "1"


def _number(setting, default):
    try:
        return int(os.environ.get(setting, default))
    except ValueError:
        return default


def _daily_limit(kind):
    return _number(DAILY_SETTINGS[kind], DAILY_DEFAULTS[kind])


def _visitor_limit(kind):
    return _number(VISITOR_SETTINGS[kind], VISITOR_DEFAULTS[kind])


def _today():
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _visitor_key():                                             # a scrambled id for this visitor
    address = ""
    try:
        headers = st.context.headers                            # the request headers sent by the visitor's browser
        forwarded = headers.get("X-Forwarded-For", "") or headers.get("X-Real-Ip", "")
        address = forwarded.split(",")[0].strip()               # the first address is the visitor's own
    except Exception:
        address = ""                                            # headers not available (for example on your own computer)
    if address:
        return "address:" + hashlib.sha256(address.encode()).hexdigest()[:16]
    if "_visitor_id" not in st.session_state:                   # fallback: one id per browser session
        st.session_state["_visitor_id"] = uuid.uuid4().hex
    return "session:" + st.session_state["_visitor_id"]


def _new_day_check(s):
    if s["day"] != _today():                                    # a new day: start counting again
        s["day"] = _today()
        s["everyone"] = {"analysis": 0, "followup": 0}
        s["visitors"] = {}


def take(kind):                                                 # kind is "analysis" or "followup"; None if allowed, else a message
    if not enabled():
        return None
    s = _state()
    key = _visitor_key()
    with s["lock"]:
        _new_day_check(s)
        mine = s["visitors"].setdefault(key, {"analysis": 0, "followup": 0})
        if mine[kind] >= _visitor_limit(kind):
            return (f"You have used your {_visitor_limit(kind)} free {WHAT[kind]} for today. "
                    "Thanks for trying AutoAnalyst! Please come back tomorrow, "
                    "or see the README for screenshots and benchmark results.")
        if s["everyone"][kind] >= _daily_limit(kind):
            return ("Today's free demo limit has been reached, because this demo shares a small free AI quota. "
                    "Please try again tomorrow, or see the README for screenshots and benchmark results.")
        mine[kind] += 1
        s["everyone"][kind] += 1
        return None


def remaining_text():                                           # a small line shown above the Start button
    if not enabled():
        return ""
    s = _state()
    key = _visitor_key()
    with s["lock"]:
        _new_day_check(s)
        used = s["visitors"].get(key, {}).get("analysis", 0)
    left = max(_visitor_limit("analysis") - used, 0)
    return f"Free demo: you have {left} of {_visitor_limit('analysis')} analyses left today."