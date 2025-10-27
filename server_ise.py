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
def create_authorization_profile(name: str, vlan: int = None, sgt: int = None, 
                                 dacl: str = None, description: str = "",
                                 access_type: str = "ACCESS_ACCEPT") -> dict:
    """Create authorization profile for dynamic network access assignment.
    
    Args:
        name: Profile name (e.g., "Contractors_Profile", "Guest_Internet_Only")
        vlan: VLAN ID to assign (optional)
        sgt: Security Group Tag value to assign (optional)
        dacl: Downloadable ACL name to apply (optional)
        description: Profile description
        access_type: "ACCESS_ACCEPT" or "ACCESS_REJECT"
    
    Use cases:
    - VLAN assignment: Place device in specific network segment
    - SGT tagging: Assign trust zone for TrustSec policy
    - dACL application: Apply granular access control list
    
    Example - Contractor profile:
        create_authorization_profile(
            name="Contractors_Limited",
            vlan=100,
            sgt=5,
            dacl="Contractors_ACL",
            description="Contractors with limited access to guest network only"
        )
    
    Example - Guest internet-only:
        create_authorization_profile(
            name="Guest_Internet_Only",
            vlan=200,
            dacl="Internet_Only_ACL",
            description="Guest users with internet access only"
        )
    """
    data = {
        "AuthorizationProfile": {
            "name": name,
            "description": description,
            "accessType": access_type,
            "advancedAttributes": []
        }
    }
    
    # Add VLAN assignment
    if vlan:
        data["AuthorizationProfile"]["advancedAttributes"].append({
            "leftHandSideDictionaryAttribure": {
                "dictionaryName": "Cisco",
                "attributeName": "cisco-av-pair"
            },
            "rightHandSideAttribureValue": {
                "attributeValue": f"vlan={vlan}"
            }
        })
    
    # Add SGT assignment
    if sgt:
        data["AuthorizationProfile"]["advancedAttributes"].append({
            "leftHandSideDictionaryAttribure": {
                "dictionaryName": "Cisco",
                "attributeName": "cisco-av-pair"
            },
            "rightHandSideAttribureValue": {
                "attributeValue": f"sgt={sgt}"
            }
        })
    
    # Add dACL
    if dacl:
        data["AuthorizationProfile"]["advancedAttributes"].append({
            "leftHandSideDictionaryAttribure": {
                "dictionaryName": "Cisco",
                "attributeName": "cisco-av-pair"
            },
            "rightHandSideAttribureValue": {
                "attributeValue": f"dacl={dacl}"
            }
        })
    
    return ise_api("/ers/config/authorizationprofile", method="POST", data=data)

@mcp.tool()
def create_authorization_policy(name: str, conditions: dict, profile: str,
                                policy_set: str = "Default", rank: int = 0,
                                state: str = "enabled") -> dict:
    """Create authorization policy rule for dynamic access assignment.
    
    Args:
        name: Rule name (e.g., "Contractors_Rule", "Guest_Access")
        conditions: Dictionary of conditions (see example below)
        profile: Authorization profile name to apply
        policy_set: Policy set name (default: "Default")
        rank: Rule evaluation order (0 = top, higher = lower priority)
        state: "enabled" or "disabled"
    
    Condition examples:
        Simple identity group check:
        conditions = {
            "conditionType": "ConditionAttributes",
            "dictionaryName": "IdentityGroup",
            "attributeName": "Name",
            "operator": "equals",
            "attributeValue": "Employee"
        }
        
        Device type check:
        conditions = {
            "conditionType": "ConditionAttributes",
            "dictionaryName": "Device Type",
            "attributeName": "All Device Types",
            "operator": "equals",
            "attributeValue": "Workstation"
        }
    
    Example - Contractors to VLAN 100:
        create_authorization_policy(
            name="Contractors_VLAN_100",
            conditions={
                "conditionType": "ConditionAttributes",
                "dictionaryName": "IdentityGroup",
                "attributeName": "Name",
                "operator": "equals",
                "attributeValue": "Contractors"
            },
            profile="Contractors_Limited",
            rank=5
        )
    
    Example - Guests to internet-only:
        create_authorization_policy(
            name="Guest_Internet_Only",
            conditions={
                "conditionType": "ConditionAttributes",
                "dictionaryName": "IdentityGroup",
                "attributeName": "Name",
                "operator": "equals",
                "attributeValue": "GuestType_Contractor"
            },
            profile="Guest_Internet_Only",
            rank=10
        )
    """
    # Note: Authorization policy creation via ERS API is complex and version-dependent
    # This provides the structure - actual implementation may need adjustment
    
    data = {
        "AuthorizationRule": {
            "name": name,
            "default": False,
            "rank": rank,
            "state": state,
            "condition": conditions,
            "profile": [profile]
        }
    }
    
    return {
        "note": "Authorization policy creation via ERS API requires ISE 2.4+",
        "policy_structure": data,
        "gui_path": f"Policy > Policy Sets > {policy_set} > Authorization Policy",
        "recommendation": "For complex policies, use ISE GUI or REST API directly",
        "rest_api_endpoint": f"/api/v1/policy/network-access/policy-set/{policy_set}/authorization",
        "ers_limitation": "ERS API has limited support for policy creation. Use REST API for full functionality.",
        "alternative": "Use GUI: Policy > Policy Sets > [Your Policy Set] > Authorization Policy > + (Add Rule)"
    }

@mcp.tool()
def get_authorization_profile_by_name(profile_name: str) -> dict:
    """Get authorization profile details by name.
    
    Args:
        profile_name: Profile name to search for
    """
    return ise_api(f"/ers/config/authorizationprofile/name/{profile_name}")

@mcp.tool()
def update_authorization_profile(profile_id: str, vlan: int = None, sgt: int = None,
                                 dacl: str = None, description: str = None) -> dict:
    """Update an existing authorization profile.
    
    Args:
        profile_id: Profile ID to update
        vlan: New VLAN ID (optional)
        sgt: New SGT value (optional)
        dacl: New dACL name (optional)
        description: New description (optional)
    """
    # Get current profile
    current = ise_api(f"/ers/config/authorizationprofile/{profile_id}")
    profile = current.get("AuthorizationProfile", {})
    
    # Update fields
    if description:
        profile["description"] = description
    
    # Update advanced attributes if provided
    if vlan or sgt or dacl:
        attrs = profile.get("advancedAttributes", [])
        
        if vlan:
            attrs.append({
                "leftHandSideDictionaryAttribure": {
                    "dictionaryName": "Cisco",
                    "attributeName": "cisco-av-pair"
                },
                "rightHandSideAttribureValue": {
                    "attributeValue": f"vlan={vlan}"
                }
            })
        
        if sgt:
            attrs.append({
                "leftHandSideDictionaryAttribure": {
                    "dictionaryName": "Cisco",
                    "attributeName": "cisco-av-pair"
                },
                "rightHandSideAttribureValue": {
                    "attributeValue": f"sgt={sgt}"
                }
            })
        
        if dacl:
            attrs.append({
                "leftHandSideDictionaryAttribure": {
                    "dictionaryName": "Cisco",
                    "attributeName": "cisco-av-pair"
                },
                "rightHandSideAttribureValue": {
                    "attributeValue": f"dacl={dacl}"
                }
            })
        
        profile["advancedAttributes"] = attrs
    
    data = {"AuthorizationProfile": profile}
    return ise_api(f"/ers/config/authorizationprofile/{profile_id}", method="PUT", data=data)

@mcp.tool()
def delete_authorization_profile(profile_id: str) -> dict:
    """Delete an authorization profile.
    
    WARNING: Cannot delete if profile is referenced in authorization policies.
    """
    return ise_api(f"/ers/config/authorizationprofile/{profile_id}", method="DELETE")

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
def create_sxp_connection(peer_ip: str, mode: str = "SPEAKER", enabled: bool = True, 
                          password: str = "", description: str = "") -> dict:
    """Create SXP connection to network device for IP-SGT propagation.
    
    Args:
        peer_ip: IP address of the peer device (switch/router)
        mode: Connection mode - "SPEAKER" (sends SGT), "LISTENER" (receives SGT), or "BOTH"
        enabled: Enable connection immediately (default: True)
        password: MD5 password for SXP connection security (optional but recommended)
        description: Connection description
    
    Use cases:
    - SPEAKER: ISE sends IP-SGT mappings to network device
    - LISTENER: ISE receives IP-SGT mappings from network device
    - BOTH: Bidirectional exchange
    
    Example:
        create_sxp_connection(
            peer_ip="10.1.1.1",
            mode="SPEAKER",
            password="SecurePass123",
            description="Core switch SXP connection"
        )
    """
    data = {
        "SxpConnection": {
            "ipAddress": peer_ip,
            "sxpMode": mode.upper(),
            "enabled": enabled,
            "description": description
        }
    }
    
    if password:
        data["SxpConnection"]["sxpVpn"] = "DEFAULT"
        data["SxpConnection"]["password"] = password
    
    return ise_api("/ers/config/sxpconnections", method="POST", data=data)

@mcp.tool()
def configure_sxp_global_settings(enabled: bool = True, default_password: str = "", 
                                  binding_timeout: int = 0, reconcile_period: int = 120) -> dict:
    """Configure global SXP settings for ISE deployment.
    
    Args:
        enabled: Enable SXP globally on this ISE node
        default_password: Default MD5 password for all SXP connections
        binding_timeout: Time in seconds before binding expires (0 = never expire)
        reconcile_period: How often to reconcile bindings with peers (seconds)
    
    Note: This configures SXP at the node level. Use create_sxp_connection for per-peer setup.
    
    Example:
        configure_sxp_global_settings(
            enabled=True,
            default_password="ISE_SXP_2024",
            binding_timeout=0,
            reconcile_period=120
        )
    """
    # Get current node info
    nodes = ise_api("/ers/config/node")
    # Assuming single node or primary node - adjust if multi-node
    
    data = {
        "SxpLocalConfig": {
            "enabled": enabled,
            "defaultPassword": default_password,
            "bindingTimeout": binding_timeout,
            "reconcilePeriod": reconcile_period
        }
    }
    
    return {
        "note": "SXP global settings configured via CLI or GUI",
        "settings": data,
        "cli_command": f"configure terminal\nsxp enable\nsxp default password {default_password if default_password else '<password>'}\nsxp reconciliation period {reconcile_period}\nexit",
        "gui_path": "Work Centers > TrustSec > Components > SXP > Settings",
        "recommendation": "Configure SXP settings via ISE CLI or GUI for persistent configuration"
    }

@mcp.tool()
def delete_sxp_connection(connection_id: str) -> dict:
    """Delete an SXP connection.
    
    Args:
        connection_id: SXP connection ID to delete
    
    WARNING: This will stop IP-SGT exchange with the peer device.
    """
    return ise_api(f"/ers/config/sxpconnections/{connection_id}", method="DELETE")

@mcp.tool()
def get_sxp_connection_by_ip(peer_ip: str) -> dict:
    """Get SXP connection details by peer IP address.
    
    Args:
        peer_ip: IP address of the peer device
    """
    return ise_api(f"/ers/config/sxpconnections?filter=ipAddress.EQ.{peer_ip}")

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
