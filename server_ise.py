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

# ═══════════════════════════════════════════════════════════════
# ZERO TRUST & DYNAMIC ACCESS CONTROL - MVP IMPLEMENTATION
# ═══════════════════════════════════════════════════════════════

# ──────────────────────────────────────────────────────────────
# Session Monitoring (8 tools)
# Real-time visibility into active sessions
# ──────────────────────────────────────────────────────────────

@mcp.tool()
def get_active_sessions(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """Get all active user/device sessions with authentication details.
    
    Returns WHO is connected, WHAT device, WHERE, and their assigned SGT.
    Essential for Zero Trust continuous monitoring.
    """
    resp = ise_api("/admin/API/mnt/Session/ActiveList")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_session_by_mac(mac_address: str) -> dict:
    """Get active session details for a specific MAC address.
    
    Args:
        mac_address: MAC address (any format: AA:BB:CC:DD:EE:FF or AABBCCDDEEFF)
    
    Returns session info including: username, IP, SGT, device type, auth method, location
    """
    # Normalize MAC format
    mac = mac_address.replace(":", "").replace("-", "").replace(".", "").upper()
    formatted_mac = ":".join([mac[i:i+2] for i in range(0, 12, 2)])
    
    return ise_api(f"/admin/API/mnt/Session/MACAddress/{formatted_mac}")

@mcp.tool()
def get_session_by_username(username: str) -> dict:
    """Get all active sessions for a specific username.
    
    Useful for detecting: user logged in from multiple locations (anomaly detection).
    """
    return ise_api(f"/admin/API/mnt/Session/UserName/{username}")

@mcp.tool()
def get_session_by_ip(ip_address: str) -> dict:
    """Get active session for a specific IP address.
    
    Quick session lookup during incident response.
    """
    return ise_api(f"/admin/API/mnt/Session/IPAddress/{ip_address}")

@mcp.tool()
def get_profiled_endpoints(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """Get endpoints with profiling data (device type, OS, manufacturer).
    
    Shows what ISE has learned about devices - critical for IoT segmentation.
    """
    resp = ise_api("/admin/API/mnt/Session/ProfiledEndpoint")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_endpoint_by_mac_extended(mac_address: str) -> dict:
    """Get rich endpoint details including profiling, authentication history, and current SGT.
    
    Combines endpoint info with session data for complete device context.
    """
    # Normalize MAC
    mac = mac_address.replace(":", "").replace("-", "").replace(".", "").upper()
    formatted_mac = ":".join([mac[i:i+2] for i in range(0, 12, 2)])
    
    try:
        # Get endpoint details
        endpoint = ise_api(f"/ers/config/endpoint/name/{formatted_mac}")
        # Get session if active
        try:
            session = ise_api(f"/admin/API/mnt/Session/MACAddress/{formatted_mac}")
        except:
            session = {"status": "Not currently connected"}
        
        return {
            "endpoint": endpoint,
            "active_session": session
        }
    except Exception as e:
        return {"error": str(e), "mac_address": mac_address}

@mcp.tool()
def get_authentication_status(mac_address: str) -> dict:
    """Get recent authentication attempts and status for a device.
    
    Shows: authentication method used, success/failure, policy applied, SGT assigned.
    """
    mac = mac_address.replace(":", "").replace("-", "").replace(".", "").upper()
    formatted_mac = ":".join([mac[i:i+2] for i in range(0, 12, 2)])
    
    return ise_api(f"/admin/API/mnt/AuthStatus/MACAddress/{formatted_mac}")

@mcp.tool()
def search_sessions_by_sgt(sgt_value: int, limit: int = 20) -> dict:
    """Find all active sessions with a specific SGT (Security Group Tag).
    
    Example use cases:
    - Find all devices in Quarantine (SGT 255)
    - List all Contractors currently connected (SGT 5)
    - Audit who has access to PCI scope (SGT 15)
    """
    sessions = ise_api("/admin/API/mnt/Session/ActiveList")
    # Filter by SGT (implementation depends on ISE API response structure)
    return {
        "sgt_value": sgt_value,
        "note": "Filter sessions by SGT from ActiveList response",
        "all_sessions": sessions
    }

# ──────────────────────────────────────────────────────────────
# Security Group Tag (SGT) Management (8 tools)
# Define and manage trust zones
# ──────────────────────────────────────────────────────────────

@mcp.tool()
def get_security_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all security groups (SGTs). Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/sgt")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_sgt_by_id(sgt_id: str) -> dict:
    """Get detailed information about a specific SGT by ID.
    
    Returns: name, value (tag number), description, generation ID
    """
    return ise_api(f"/ers/config/sgt/{sgt_id}")

@mcp.tool()
def get_sgt_by_name(sgt_name: str) -> dict:
    """Search for SGT by name.
    
    Args:
        sgt_name: SGT name (e.g., "Employees", "Contractors", "Quarantine")
    """
    return ise_api(f"/ers/config/sgt/name/{sgt_name}")

@mcp.tool()
def create_sgt(name: str, value: int, description: str = "") -> dict:
    """Create a new Security Group Tag (trust zone).
    
    Args:
        name: SGT name (e.g., "PCI_Cardholder_Data", "IoT_Devices")
        value: SGT numeric value (2-65519, avoid reserved ranges)
        description: Purpose of this trust zone
    
    Example:
        create_sgt("Contractors", 5, "External contractor devices")
    """
    data = {
        "Sgt": {
            "name": name,
            "value": value,
            "description": description
        }
    }
    return ise_api("/ers/config/sgt", method="POST", data=data)

@mcp.tool()
def update_sgt(sgt_id: str, name: str = None, description: str = None) -> dict:
    """Update an existing SGT's name or description.
    
    Note: SGT value cannot be changed after creation (ISE limitation).
    """
    # First get current SGT
    current = ise_api(f"/ers/config/sgt/{sgt_id}")
    sgt = current.get("Sgt", {})
    
    # Update fields
    if name:
        sgt["name"] = name
    if description:
        sgt["description"] = description
    
    data = {"Sgt": sgt}
    return ise_api(f"/ers/config/sgt/{sgt_id}", method="PUT", data=data)

@mcp.tool()
def delete_sgt(sgt_id: str) -> dict:
    """Delete a Security Group Tag.
    
    WARNING: Cannot delete if SGT is:
    - Used in authorization policies
    - Referenced in TrustSec matrix
    - Assigned to active sessions
    """
    return ise_api(f"/ers/config/sgt/{sgt_id}", method="DELETE")

@mcp.tool()
def get_sgt_by_value(sgt_value: int) -> dict:
    """Search for SGT by its numeric value.
    
    Args:
        sgt_value: SGT number (e.g., 4 = Employees, 255 = Quarantine)
    """
    all_sgts = ise_api("/ers/config/sgt")
    # Filter by value (implementation depends on response structure)
    return {
        "sgt_value": sgt_value,
        "note": "Search SGT list by value",
        "all_sgts": all_sgts
    }

@mcp.tool()
def get_default_sgts() -> dict:
    """Get ISE's built-in default SGTs.
    
    Returns reserved SGTs like:
    - Unknown (0)
    - TrustSec_Devices (2)
    - Employees (4)
    - Quarantine (255)
    """
    return ise_api("/ers/config/sgt?filter=isDefault.EQ.true")

# ──────────────────────────────────────────────────────────────
# Security Group ACL (SGACL) Management (5 tools)
# Define granular access controls within policy matrix
# ──────────────────────────────────────────────────────────────

@mcp.tool()
def get_sgacls(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all Security Group ACLs (SGACLs).
    
    SGACLs define WHAT access is permitted between SGTs.
    Examples: Permit_IP, Deny_IP, HTTPS_Only, Database_Access
    """
    resp = ise_api("/ers/config/sgacl")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_sgacl_by_id(sgacl_id: str) -> dict:
    """Get detailed SGACL information including ACL content.
    
    Shows the actual access control entries (ACEs) that define permitted traffic.
    """
    return ise_api(f"/ers/config/sgacl/{sgacl_id}")

@mcp.tool()
def get_sgacl_by_name(sgacl_name: str) -> dict:
    """Search for SGACL by name.
    
    Args:
        sgacl_name: SGACL name (e.g., "Permit_IP", "HTTPS_Only")
    """
    return ise_api(f"/ers/config/sgacl/name/{sgacl_name}")

@mcp.tool()
def create_sgacl(name: str, description: str, ip_version: str, acl_content: str) -> dict:
    """Create a new Security Group ACL for granular access control.
    
    Args:
        name: SGACL name (e.g., "Database_Access", "Web_Only")
        description: Purpose of this ACL
        ip_version: "IPV4", "IPV6", or "IP_AGNOSTIC"
        acl_content: ACL entries (e.g., "permit tcp dst eq 443\\npermit tcp dst eq 80")
    
    Example:
        create_sgacl(
            name="HTTPS_Only",
            description="Allow HTTPS traffic only",
            ip_version="IPV4",
            acl_content="permit tcp dst eq 443"
        )
    """
    data = {
        "Sgacl": {
            "name": name,
            "description": description,
            "ipVersion": ip_version,
            "aclcontent": acl_content
        }
    }
    return ise_api("/ers/config/sgacl", method="POST", data=data)

@mcp.tool()
def update_sgacl(sgacl_id: str, acl_content: str = None, description: str = None) -> dict:
    """Update an existing SGACL's content or description.
    
    Use this to refine access rules as security requirements evolve.
    """
    # Get current SGACL
    current = ise_api(f"/ers/config/sgacl/{sgacl_id}")
    sgacl = current.get("Sgacl", {})
    
    # Update fields
    if acl_content:
        sgacl["aclcontent"] = acl_content
    if description:
        sgacl["description"] = description
    
    data = {"Sgacl": sgacl}
    return ise_api(f"/ers/config/sgacl/{sgacl_id}", method="PUT", data=data)

@mcp.tool()
def delete_sgacl(sgacl_id: str) -> dict:
    """Delete a Security Group ACL.
    
    WARNING: Cannot delete if SGACL is referenced in TrustSec matrix cells.
    """
    return ise_api(f"/ers/config/sgacl/{sgacl_id}", method="DELETE")

# ──────────────────────────────────────────────────────────────
# TrustSec Egress Policy Matrix (7 tools)
# The CORE of Zero Trust - define who can access what
# ──────────────────────────────────────────────────────────────

@mcp.tool()
def get_egress_matrix_cells(limit: int = 100, fields: list | None = None, raw: bool = False) -> dict:
    """Get the complete TrustSec egress policy matrix.
    
    The matrix defines access control between all SGT pairs:
    Source SGT → Destination SGT = Action (PERMIT/DENY/SGACL)
    
    This IS your Zero Trust policy. Essential for audit and compliance.
    """
    resp = ise_api("/ers/config/egressmatrixcell")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def get_matrix_cell(source_sgt_id: str, dest_sgt_id: str) -> dict:
    """Get specific policy between two SGTs.
    
    Args:
        source_sgt_id: Source SGT ID or name
        dest_sgt_id: Destination SGT ID or name
    
    Returns: The SGACL or action applied when source tries to access destination
    
    Example:
        get_matrix_cell("Contractors", "Servers")
        → Returns: DENY (contractors blocked from servers)
    """
    # Search for the matrix cell with these SGTs
    return ise_api(f"/ers/config/egressmatrixcell?filter=sourceSgtId.EQ.{source_sgt_id},destinationSgtId.EQ.{dest_sgt_id}")

@mcp.tool()
def get_matrix_cells_for_sgt(sgt_id: str, direction: str = "source") -> dict:
    """Get all matrix cells where SGT is source or destination.
    
    Args:
        sgt_id: SGT ID to query
        direction: "source" or "destination"
    
    Use cases:
    - "What can Contractors access?" → direction="source"
    - "Who can access Servers?" → direction="destination"
    """
    if direction == "source":
        return ise_api(f"/ers/config/egressmatrixcell?filter=sourceSgtId.EQ.{sgt_id}")
    else:
        return ise_api(f"/ers/config/egressmatrixcell?filter=destinationSgtId.EQ.{sgt_id}")

@mcp.tool()
def create_matrix_cell(source_sgt_id: str, dest_sgt_id: str, sgacl_id: str = None, 
                       default_rule: str = "DENY_IP", description: str = "") -> dict:
    """Create a new TrustSec policy matrix cell (access rule).
    
    Args:
        source_sgt_id: Source SGT ID (who is trying to access)
        dest_sgt_id: Destination SGT ID (what they're trying to access)
        sgacl_id: SGACL ID to apply (if None, uses default_rule)
        default_rule: "PERMIT_IP", "DENY_IP", or "NONE" (if sgacl_id provided)
        description: Policy description
    
    Example - Zero Trust default deny:
        create_matrix_cell(
            source_sgt_id="5",  # Contractors
            dest_sgt_id="10",   # Servers
            default_rule="DENY_IP",
            description="Contractors blocked from servers"
        )
    
    Example - Granular access:
        create_matrix_cell(
            source_sgt_id="4",  # Employees
            dest_sgt_id="10",   # Servers
            sgacl_id="HTTPS_Only_ID",
            description="Employees can access servers via HTTPS only"
        )
    """
    data = {
        "EgressMatrixCell": {
            "sourceSgtId": source_sgt_id,
            "destinationSgtId": dest_sgt_id,
            "matrixCellStatus": "ENABLED",
            "description": description
        }
    }
    
    if sgacl_id:
        data["EgressMatrixCell"]["sgacls"] = [sgacl_id]
        data["EgressMatrixCell"]["defaultRule"] = "NONE"
    else:
        data["EgressMatrixCell"]["defaultRule"] = default_rule
    
    return ise_api("/ers/config/egressmatrixcell", method="POST", data=data)

@mcp.tool()
def update_matrix_cell(cell_id: str, sgacl_id: str = None, default_rule: str = None, 
                       description: str = None) -> dict:
    """Update an existing matrix cell policy.
    
    Use cases:
    - Tighten security: change PERMIT to HTTPS_Only
    - Incident response: change to DENY during breach
    - Restore access: change DENY back to PERMIT after remediation
    """
    # Get current cell
    current = ise_api(f"/ers/config/egressmatrixcell/{cell_id}")
    cell = current.get("EgressMatrixCell", {})
    
    # Update fields
    if sgacl_id:
        cell["sgacls"] = [sgacl_id]
        cell["defaultRule"] = "NONE"
    if default_rule and not sgacl_id:
        cell["defaultRule"] = default_rule
    if description:
        cell["description"] = description
    
    data = {"EgressMatrixCell": cell}
    return ise_api(f"/ers/config/egressmatrixcell/{cell_id}", method="PUT", data=data)

@mcp.tool()
def delete_matrix_cell(cell_id: str) -> dict:
    """Delete a matrix cell (remove explicit policy).
    
    After deletion, traffic reverts to default egress policy (catch-all).
    Typically used to return to default DENY.
    """
    return ise_api(f"/ers/config/egressmatrixcell/{cell_id}", method="DELETE")

@mcp.tool()
def get_default_egress_policy() -> dict:
    """Get the default catch-all egress policy.
    
    This policy applies when no explicit matrix cell exists.
    Best practice: Set to DENY_IP for Zero Trust.
    """
    # The default policy is typically a special matrix cell with source=ANY, dest=ANY
    return ise_api("/ers/config/egressmatrixcell?filter=sourceSgtId.EQ.ANY")

# ──────────────────────────────────────────────────────────────
# IP-SGT Static Mappings (4 tools)
# For devices that don't support 802.1X authentication
# ──────────────────────────────────────────────────────────────

@mcp.tool()
def get_sgt_mappings(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all IP-to-SGT static mappings.
    
    Used for devices that can't authenticate (printers, IoT, legacy systems).
    Maps IP address/subnet → SGT for TrustSec policy enforcement.
    """
    resp = ise_api("/ers/config/sgtmapping")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
def create_sgt_mapping(ip_address: str, sgt_id: str, vrf: str = "DEFAULT", 
                       description: str = "") -> dict:
    """Create a static IP-to-SGT mapping.
    
    Args:
        ip_address: IP address or subnet (e.g., "10.1.100.50" or "10.1.100.0/24")
        sgt_id: SGT ID to assign
        vrf: VRF name (default: "DEFAULT")
        description: Mapping description
    
    Example:
        create_sgt_mapping(
            ip_address="10.1.100.0/24",
            sgt_id="10",  # IoT_Devices
            description="IP cameras subnet"
        )
    """
    data = {
        "SgtMapping": {
            "ip": ip_address,
            "sgtId": sgt_id,
            "vrf": vrf,
            "description": description
        }
    }
    return ise_api("/ers/config/sgtmapping", method="POST", data=data)

@mcp.tool()
def delete_sgt_mapping(mapping_id: str) -> dict:
    """Delete a static IP-to-SGT mapping.
    
    Device will no longer have SGT assigned via static mapping.
    """
    return ise_api(f"/ers/config/sgtmapping/{mapping_id}", method="DELETE")

@mcp.tool()
def search_mappings_by_subnet(subnet: str) -> dict:
    """Search for IP-SGT mappings within a subnet.
    
    Args:
        subnet: Subnet to search (e.g., "10.1.100.0/24")
    
    Useful for finding all static mappings in a network segment.
    """
    return ise_api(f"/ers/config/sgtmapping?filter=ip.CONTAINS.{subnet}")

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
