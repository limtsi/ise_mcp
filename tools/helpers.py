"""Helper functions and shared utilities for ISE API interactions"""
import os
import yaml
import requests
import logging

logger = logging.getLogger(__name__)

# Load ISE configuration
def load_ise_config():
    """Load ISE configuration from YAML file."""
    default_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config_prod.yaml")
    config_env = os.environ.get("ISE_CONFIG_FILE")
    if config_env:
        config_file = config_env if os.path.isabs(config_env) else os.path.join(os.path.dirname(os.path.dirname(__file__)), config_env)
    else:
        config_file = default_config_path
    
    with open(config_file) as f:
        config = yaml.safe_load(f)
    
    return config

# Global config
_config = load_ise_config()
ISE_URL = _config["ise_url"]
USERNAME = _config["username"]
PASSWORD = _config["password"]
VERIFY_SSL = _config.get("verify_ssl", False)

def ise_api(path, method="GET", data=None):
    """Helper function to make ISE API calls."""
    url = f"{ISE_URL}{path}"
    auth = (USERNAME, PASSWORD)
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    resp = requests.request(method, url, auth=auth, json=data, verify=VERIFY_SSL, headers=headers)
    resp.raise_for_status()
    return resp.json() if resp.text else {}

def ise_api_raw(path, method="GET", data=None):
    """Helper function for raw API responses (for DELETE operations)."""
    url = f"{ISE_URL}{path}"
    auth = (USERNAME, PASSWORD)
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    resp = requests.request(method, url, auth=auth, json=data, verify=VERIFY_SSL, headers=headers)
    resp.raise_for_status()
    return {"status": resp.status_code, "message": "Success"}

# Token-usage optimizers
def _extract_resources(resp: dict) -> list:
    """Best-effort extraction of ERS SearchResult resources list."""
    if isinstance(resp, list):
        return resp
    if not isinstance(resp, dict):
        return []
    sr = resp.get("SearchResult") or {}
    resources = sr.get("resources") or sr.get("items") or []
    return resources if isinstance(resources, list) else []

def _pick_fields(obj: dict, fields: list | None) -> dict:
    """Extract only specified fields from object."""
    if not isinstance(obj, dict):
        return obj
    if not fields:
        fields = ["id", "name", "description", "link", "ipaddress", "mac", "groupId"]
    return {k: v for k, v in obj.items() if k in fields}

def summarize_list(resp: dict, *, fields: list | None = None, limit: int = 20) -> dict:
    """Return a compact summary with total and limited items using selected fields."""
    total = 0
    if isinstance(resp, dict):
        sr = resp.get("SearchResult")
        if isinstance(sr, dict):
            total = sr.get("total") or sr.get("count") or 0
    resources = _extract_resources(resp)
    items = resources[: max(0, limit)] if limit else resources
    compact = []
    for itm in items:
        compact.append(_pick_fields(itm, fields))
    return {"total": total or len(resources), "items": compact}

def get_gui_link(path: str = "") -> str:
    """Generate GUI link for ISE console."""
    return f"{ISE_URL}/#/{path}" if path else ISE_URL
