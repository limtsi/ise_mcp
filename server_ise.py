import os
import yaml
import requests
from fastmcp import FastMCP

# Load config (always use absolute path)
default_config_path = os.path.join(os.path.dirname(__file__), "config_prod.yaml")
config_env = os.environ.get("ISE_CONFIG_FILE")
if config_env:
    CONFIG_FILE = config_env if os.path.isabs(config_env) else os.path.join(os.path.dirname(__file__), config_env)
else:
    CONFIG_FILE = default_config_path

# Load ISE configuration
with open(CONFIG_FILE) as f:
    config = yaml.safe_load(f)

ISE_URL = config["ise_url"]
USERNAME = config["username"]
PASSWORD = config["password"]
VERIFY_SSL = config.get("verify_ssl", False)

def ise_api(path, method="GET", data=None):
    """Helper function to make ISE API calls."""
    url = f"{ISE_URL}{path}"
    auth = (USERNAME, PASSWORD)
    headers = {"Accept": "application/json"}
    resp = requests.request(method, url, auth=auth, json=data, verify=VERIFY_SSL, headers=headers)
    resp.raise_for_status()
    return resp.json() if resp.text else {}

# ------------------------
# Token-usage optimizers
# ------------------------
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
    if not isinstance(obj, dict):
        return obj
    if not fields:
        # default compact fields common in ERS resources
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

# Initialize FastMCP server
mcp = FastMCP("Cisco ISE MCP")

# System & Health Tools
@mcp.tool()
def get_ise_health() -> dict:
    """Get Cisco ISE node health and version information."""
    return ise_api("/ers/config/node/versioninfo")

@mcp.tool()
def get_deployment_nodes() -> dict:
    """List all ISE deployment nodes with role and status information."""
    return ise_api("/ers/config/node")

@mcp.tool()
def get_system_summary() -> dict:
    """Get comprehensive ISE system summary including version, nodes, devices, and endpoints.
    
    Returns a consolidated view of the ISE deployment for quick system overview.
    """
    try:
        health = ise_api("/ers/config/node/versioninfo")
        nodes = ise_api("/ers/config/node")
        devices = ise_api("/ers/config/networkdevice")
        endpoints = ise_api("/ers/config/endpoint")
        
        return {
            "health": health,
            "deployment_info": nodes,
            "network_devices_count": devices.get("SearchResult", {}).get("total", 0),
            "endpoints_count": endpoints.get("SearchResult", {}).get("total", 0),
            "gui_troubleshooting_links": {
                "alarms": f"{ISE_URL}/#alarms",
                "radius_live_logs": f"{ISE_URL}/#radius_livelogs",
                "authentication_reports": f"{ISE_URL}/#authentication_reports",
                "system_diagnostics": f"{ISE_URL}/#system_diagnostics"
            }
        }
    except Exception as e:
        return {"error": str(e), "message": "Unable to fetch complete system summary"}

# Network Device Management
@mcp.tool()
def get_network_devices(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all network devices (NADs). Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/networkdevice")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_network_device_by_id(device_id: str) -> dict:
    """Get detailed information about a specific network device by ID."""
    return ise_api(f"/ers/config/networkdevice/{device_id}")

@mcp.tool()
def add_network_device(name: str, ip: str, shared_secret: str, device_type: str = "Cisco") -> dict:
    """Add a new network device to ISE.
    
    Args:
        name: Device name
        ip: Device IP address
        shared_secret: RADIUS shared secret
        device_type: Device type (default: Cisco)
    """
    data = {
        "NetworkDevice": {
            "name": name,
            "ipAddress": ip,
            "NetworkDeviceIPList": [{"ipaddress": ip, "mask": 32}],
            "authenticationSettings": {
                "radiusSharedSecret": shared_secret,
                "enableKeyWrap": False
            }
        }
    }
    return ise_api("/ers/config/networkdevice", method="POST", data=data)

# Network Device Group Management
@mcp.tool()
def get_network_device_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all network device groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/networkdevicegroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Endpoint Identity Management
@mcp.tool()
def get_endpoints(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all registered endpoints. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/endpoint")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_endpoint_by_id(endpoint_id: str) -> dict:
    """Get detailed information about a specific endpoint by ID."""
    return ise_api(f"/ers/config/endpoint/{endpoint_id}")

@mcp.tool()
def get_endpoint_by_mac(mac_address: str) -> dict:
    """Search for endpoint by MAC address.
    
    Args:
        mac_address: MAC address in any format (e.g., AA:BB:CC:DD:EE:FF or AABBCCDDEEFF)
    """
    # Normalize MAC address format
    mac = mac_address.replace(":", "").replace("-", "").replace(".", "").upper()
    formatted_mac = ":".join([mac[i:i+2] for i in range(0, 12, 2)])
    
    return ise_api(f"/ers/config/endpoint?filter=mac.EQ.{formatted_mac}")

@mcp.tool()
def get_endpoint_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all endpoint identity groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/endpointgroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Identity & User Management
@mcp.tool()
def get_identity_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all user identity groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/identitygroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_internal_users(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all internal users. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/internaluser")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Policy Management
@mcp.tool()
def get_authorization_profiles(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List authorization profiles. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/authorizationprofile")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_downloadable_acls(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List downloadable ACLs (dACLs). Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/downloadableacl")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Guest Services
@mcp.tool()
def get_guest_users(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all guest users. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/guestuser")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_guest_types(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all guest user types. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/guesttype")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Profiling
@mcp.tool()
def get_profiler_profiles(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all profiler profiles. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/profilerprofile")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# SXP (Security Group Tag Exchange Protocol)
@mcp.tool()
def get_sxp_connections(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all SXP connections. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/sxpconnections")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_security_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all security groups (SGTs). Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/sgt")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# Troubleshooting & Helper Tools
@mcp.tool()
def get_troubleshooting_guide() -> dict:
    """Get ISE troubleshooting guide with GUI navigation links and common issue areas.
    
    Returns comprehensive troubleshooting information including:
    - GUI navigation paths for common tasks
    - Direct links to troubleshooting tools
    - Common issue categories and where to check them
    """
    return {
        "ise_url": ISE_URL,
        "gui_navigation": {
            "alarms_and_alerts": {
                "path": "Operations > Alarms",
                "url": f"{ISE_URL}/#alarms",
                "description": "View active system alarms, warnings, and critical alerts"
            },
            "authentication_logs": {
                "path": "Operations > RADIUS > Live Logs",
                "url": f"{ISE_URL}/#radius_livelogs",
                "description": "Real-time authentication and authorization logs"
            },
            "failed_attempts": {
                "path": "Operations > RADIUS > Live Logs (filter by Failed)",
                "url": f"{ISE_URL}/#radius_livelogs",
                "description": "Filter for failed authentication attempts"
            },
            "reports": {
                "path": "Operations > Reports > Reports",
                "url": f"{ISE_URL}/#reports",
                "description": "Pre-built and custom reports for analysis"
            },
            "diagnostics": {
                "path": "Operations > Troubleshoot > Diagnostic Tools",
                "url": f"{ISE_URL}/#diagnostic_tools",
                "description": "System diagnostics and health checks"
            },
            "profiling": {
                "path": "Work Centers > Profiler > Endpoints",
                "url": f"{ISE_URL}/#profiler_endpoints",
                "description": "Endpoint profiling status and issues"
            },
            "policy_sets": {
                "path": "Policy > Policy Sets",
                "url": f"{ISE_URL}/#policy_sets",
                "description": "Review and troubleshoot policy evaluation"
            },
            "system_dashboard": {
                "path": "Operations > Dashboard",
                "url": f"{ISE_URL}/#dashboard",
                "description": "Overall system health and activity metrics"
            }
        },
        "common_issues_to_check": {
            "authentication_failures": [
                "Check RADIUS Live Logs for specific failure reasons",
                "Verify network device shared secrets match",
                "Check if user/device is in correct identity group",
                "Review authorization policy conditions"
            ],
            "profiling_issues": [
                "Check endpoint profiling status in Work Centers > Profiler",
                "Verify profiling probes are enabled",
                "Review unknown endpoints list",
                "Check network device SNMPv2/v3 configuration"
            ],
            "policy_problems": [
                "Review policy set hit counts",
                "Check authorization rule conditions",
                "Verify identity group memberships",
                "Test with policy simulation tool"
            ],
            "system_health": [
                "Check Operations > Alarms for critical alerts",
                "Review disk space usage in diagnostics",
                "Verify certificate expiration dates",
                "Check database replication status (if multi-node)"
            ],
            "device_connectivity": [
                "Test RADIUS connectivity from Test AAA functionality",
                "Verify network device IP/NAD configuration",
                "Check firewall rules for RADIUS ports (1812/1813)",
                "Review CoA/Dynamic Authorization settings"
            ]
        },
        "quick_health_checks": {
            "use_mcp_tools": [
                "get_system_summary - Overall deployment overview",
                "get_network_devices - List all configured NADs",
                "get_endpoints - Check registered endpoint count",
                "get_authorization_profiles - Review available authz profiles",
                "get_security_groups - List SGTs if using TrustSec"
            ]
        }
    }

@mcp.tool()
def search_devices_by_name(name_filter: str) -> dict:
    """Search for network devices by name using a filter string.
    
    Args:
        name_filter: Name or partial name to search for (case-sensitive)
    """
    return ise_api(f"/ers/config/networkdevice?filter=name.CONTAINS.{name_filter}")

@mcp.tool()
def search_endpoints_by_identity_group(group_name: str) -> dict:
    """Search for endpoints by identity group name.
    
    Args:
        group_name: Endpoint identity group name to search for
    """
    return ise_api(f"/ers/config/endpoint?filter=groupId.CONTAINS.{group_name}")
