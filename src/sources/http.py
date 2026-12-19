"""Bounded retries for read-only career-site requests."""

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def career_session(*, allowed_methods: tuple[str, ...] = ("GET",)) -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=allowed_methods,
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retries))
    session.headers.update({
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
    })
    return session
