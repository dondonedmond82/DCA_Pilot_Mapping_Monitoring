"""Fetch raw submissions from KoboToolbox, ODK Central, or generate demo data.

Each connector returns a list of dicts (one per submission). Nested groups are
flattened later in processing.py.
"""
import logging
import time

import requests

from . import config

log = logging.getLogger(__name__)


class ConnectorError(RuntimeError):
    pass


# --------------------------------------------------------------------------
# KoboToolbox  (API v2)
# --------------------------------------------------------------------------
def fetch_kobo():
    if not (config.KOBO_TOKEN and config.KOBO_ASSET_UID):
        raise ConnectorError("Set KOBO_TOKEN and KOBO_ASSET_UID in your .env file.")
    headers = {"Authorization": f"Token {config.KOBO_TOKEN}", "Accept": "application/json"}
    url = f"{config.KOBO_URL}/api/v2/assets/{config.KOBO_ASSET_UID}/data/"
    params = {"format": "json", "limit": 1000}
    records = []
    while url:
        r = requests.get(url, headers=headers, params=params, timeout=config.REQUEST_TIMEOUT)
        if r.status_code == 401:
            raise ConnectorError("KoboToolbox refused the token (401). Check KOBO_TOKEN.")
        if r.status_code == 404:
            raise ConnectorError("Form not found (404). Check KOBO_URL and KOBO_ASSET_UID.")
        r.raise_for_status()
        payload = r.json()
        records.extend(payload.get("results", []))
        url = payload.get("next")   # pagination
        params = None               # "next" already holds the query string
    log.info("Kobo: %d submissions", len(records))
    return records


# --------------------------------------------------------------------------
# ODK Central  (OData)
# --------------------------------------------------------------------------
def _odk_token():
    r = requests.post(
        f"{config.ODK_URL}/v1/sessions",
        json={"email": config.ODK_EMAIL, "password": config.ODK_PASSWORD},
        timeout=config.REQUEST_TIMEOUT,
    )
    if r.status_code == 401:
        raise ConnectorError("ODK Central refused the email/password (401).")
    r.raise_for_status()
    return r.json()["token"]


def fetch_odk():
    if not (config.ODK_URL and config.ODK_EMAIL and config.ODK_PASSWORD):
        raise ConnectorError("Set ODK_URL, ODK_EMAIL and ODK_PASSWORD in your .env file.")
    headers = {"Authorization": f"Bearer {_odk_token()}"}
    url = (f"{config.ODK_URL}/v1/projects/{config.ODK_PROJECT_ID}/forms/"
           f"{config.ODK_FORM_ID}.svc/Submissions")
    params = {"$top": 1000, "$skip": 0, "$count": "true"}
    records = []
    while True:
        r = requests.get(url, headers=headers, params=params, timeout=config.REQUEST_TIMEOUT)
        if r.status_code == 404:
            raise ConnectorError("Form not found (404). Check ODK_PROJECT_ID and ODK_FORM_ID.")
        r.raise_for_status()
        payload = r.json()
        batch = payload.get("value", [])
        records.extend(batch)
        total = payload.get("@odata.count", len(records))
        if not batch or len(records) >= total:
            break
        params["$skip"] += len(batch)
    log.info("ODK: %d submissions", len(records))
    return records


# --------------------------------------------------------------------------
# Dispatcher with a small time-based cache
# --------------------------------------------------------------------------
_cache = {"time": 0.0, "source": None, "data": None}


def fetch(source=None, force=False):
    source = (source or config.DATA_SOURCE).lower()
    fresh = time.time() - _cache["time"] < config.CACHE_TTL
    if not force and fresh and _cache["source"] == source and _cache["data"] is not None:
        return _cache["data"]

    if source == "kobo":
        data = fetch_kobo()
    elif source == "odk":
        data = fetch_odk()
    elif source == "demo":
        from .demo import generate
        data = generate(config.DEMO_RECORDS)
    else:
        raise ConnectorError(f"Unknown DATA_SOURCE '{source}'. Use kobo, odk or demo.")

    _cache.update(time=time.time(), source=source, data=data)
    return data
