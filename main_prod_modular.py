#!/usr/bin/env python3
"""
Cisco ISE MCP Server (Production) - Modular Architecture
Provides comprehensive ISE management including TrustSec, SXP, pxGrid, and ACI integration
"""
import logging
from fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastMCP server
mcp = FastMCP("Cisco ISE MCP - Production")

# ============================================================================
# IMPORT AND REGISTER TOOL MODULES
# ============================================================================

try:
    from tools import trustsec_tools
    from tools import pxgrid_aci_integration
    from tools import sxp_tools
    
    # Register tool modules
    logger.info("Registering TrustSec tools...")
    trustsec_tools.register_trustsec_tools(mcp)
    
    logger.info("Registering pxGrid and ACI integration tools...")
    pxgrid_aci_integration.register_pxgrid_aci_tools(mcp)
    
    logger.info("Registering SXP tools...")
    sxp_tools.register_sxp_tools(mcp)
    
    logger.info("All tool modules registered successfully")
    
except ImportError as e:
    logger.error(f"Failed to import tool modules: {e}")
    raise

# ============================================================================
# SYSTEM HEALTH AND MONITORING TOOLS
# ============================================================================

from tools.helpers import ise_api, summarize_list, get_gui_link

@mcp.tool()
async def get_ise_health() -> dict:
    """Get Cisco ISE node health and version information."""
    return ise_api("/ers/config/node/versioninfo")

@mcp.tool()
async def get_deployment_nodes() -> dict:
    """List all ISE deployment nodes with role and status information."""
    return ise_api("/ers/config/node")

@mcp.tool()
async def get_system_summary() -> dict:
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
                "alarms": get_gui_link("alarms"),
                "radius_live_logs": get_gui_link("radius_livelogs"),
                "authentication_reports": get_gui_link("authentication_reports"),
                "system_diagnostics": get_gui_link("system_diagnostics")
            }
        }
    except Exception as e:
        return {"error": str(e), "message": "Unable to fetch complete system summary"}

# ============================================================================
# NETWORK DEVICE MANAGEMENT
# ============================================================================

@mcp.tool()
async def get_network_devices(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all network devices (NADs). Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/networkdevice")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
async def get_network_device_by_id(device_id: str) -> dict:
    """Get detailed information about a specific network device by ID."""
    return ise_api(f"/ers/config/networkdevice/{device_id}")

@mcp.tool()
async def add_network_device(name: str, ip: str, shared_secret: str, device_type: str = "Cisco") -> dict:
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

@mcp.tool()
async def get_network_device_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all network device groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/networkdevicegroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# ============================================================================
# ENDPOINT IDENTITY MANAGEMENT
# ============================================================================

@mcp.tool()
async def get_endpoints(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all registered endpoints. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/endpoint")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
async def get_endpoint_by_id(endpoint_id: str) -> dict:
    """Get detailed information about a specific endpoint by ID."""
    return ise_api(f"/ers/config/endpoint/{endpoint_id}")

@mcp.tool()
async def get_endpoint_by_mac(mac_address: str) -> dict:
    """Search for endpoint by MAC address.
    
    Args:
        mac_address: MAC address in any format (e.g., AA:BB:CC:DD:EE:FF or AABBCCDDEEFF)
    """
    # Normalize MAC address format
    mac = mac_address.replace(":", "").replace("-", "").replace(".", "").upper()
    formatted_mac = ":".join([mac[i:i+2] for i in range(0, 12, 2)])
    
    return ise_api(f"/ers/config/endpoint?filter=mac.EQ.{formatted_mac}")

@mcp.tool()
async def get_endpoint_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all endpoint identity groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/endpointgroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# ============================================================================
# IDENTITY & USER MANAGEMENT
# ============================================================================

@mcp.tool()
async def get_identity_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
    """List all user identity groups. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/identitygroup")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

@mcp.tool()
async def get_internal_users(limit: int = 20, fields: list | None = None, raw: bool = False) -> dict:
    """List all internal users. Set raw=true to return full ERS payload."""
    resp = ise_api("/ers/config/internaluser")
    return resp if raw else summarize_list(resp, fields=fields, limit=limit)

# ============================================================================
# TROUBLESHOOTING
# ============================================================================

@mcp.tool()
async def get_troubleshooting_guide() -> dict:
    """Get ISE troubleshooting guide with GUI navigation links and common issue areas."""
    return {
        "gui_navigation": {
            "alarms_and_alerts": {
                "path": "Operations > Alarms",
                "url": get_gui_link("alarms"),
                "description": "View active system alarms, warnings, and critical alerts"
            },
            "authentication_logs": {
                "path": "Operations > RADIUS > Live Logs",
                "url": get_gui_link("radius_livelogs"),
                "description": "Real-time authentication and authorization logs"
            },
            "failed_attempts": {
                "path": "Operations > RADIUS > Live Logs (filter by Failed)",
                "url": get_gui_link("radius_livelogs"),
                "description": "Filter for failed authentication attempts"
            },
            "reports": {
                "path": "Operations > Reports > Reports",
                "url": get_gui_link("reports"),
                "description": "Pre-built and custom reports for analysis"
            },
            "diagnostics": {
                "path": "Operations > Troubleshoot > Diagnostic Tools",
                "url": get_gui_link("diagnostic_tools"),
                "description": "System diagnostics and health checks"
            },
            "profiling": {
                "path": "Work Centers > Profiler > Endpoints",
                "url": get_gui_link("profiler_endpoints"),
                "description": "Endpoint profiling status and issues"
            },
            "policy_sets": {
                "path": "Policy > Policy Sets",
                "url": get_gui_link("policy_sets"),
                "description": "Review and troubleshoot policy evaluation"
            },
            "system_dashboard": {
                "path": "Operations > Dashboard",
                "url": get_gui_link("dashboard"),
                "description": "Overall system health and activity metrics"
            }
        },
        "common_issues_to_check": {
            "authentication_failures": [
                "Check RADIUS Live Logs for specific failure reasons",
                "Verify network device shared secrets match",
                "Check if user/device is in correct identity group",
                "Verify policy set conditions are met"
            ],
            "authorization_issues": [
                "Review authorization policy evaluation in Live Logs",
                "Check if correct authorization profile is being applied",
                "Verify SGT assignment if using TrustSec",
                "Check downloadable ACL syntax if using dACLs"
            ],
            "device_registration": [
                "Verify network device is added in ISE",
                "Check shared secret matches on both sides",
                "Ensure proper RADIUS ports are open (1812/1813)",
                "Verify device is sending to correct ISE PSN"
            ],
            "profiling_issues": [
                "Check if profiling is enabled on policy service node",
                "Verify probes are configured (DHCP, RADIUS, etc.)",
                "Review profiling policies in Work Centers > Profiler",
                "Check endpoint classification in Operations > Endpoints"
            ],
            "trustsec_problems": [
                "Verify SGT assignment in RADIUS Live Logs",
                "Check egress policy matrix has required rules",
                "Ensure network devices support TrustSec (SGT inline tag)",
                "Review SXP connections if using IP-SGT mappings"
            ]
        },
        "cli_troubleshooting": {
            "check_processes": "show application status ise",
            "view_logs": "show logging application ise-psnfailure.log tail",
            "test_radius": "test aaa radius username <user> password <pass>",
            "pxgrid_status": "show application status ise-pxgrid"
        }
    }

# ============================================================================
# SERVER ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    logger.info("Starting Cisco ISE MCP Server (Production)...")
    mcp.run()
