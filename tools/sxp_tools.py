"""SXP (Security Group Tag Exchange Protocol) Management Tools"""
from typing import Optional
import logging

logger = logging.getLogger(__name__)

from .helpers import ise_api, ise_api_raw, summarize_list, get_gui_link

def register_sxp_tools(mcp):
    """Register all SXP management tools."""
    
    # ============================================================================
    # SXP CONNECTION MANAGEMENT
    # ============================================================================
    
    @mcp.tool()
    async def get_sxp_connections(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
        """List all SXP connections. Set raw=true to return full ERS payload.
        
        SXP connections distribute IP-to-SGT bindings between ISE and network devices.
        """
        resp = ise_api("/ers/config/sxpconnections")
        return resp if raw else summarize_list(resp, fields=fields, limit=limit)
    
    @mcp.tool()
    async def create_sxp_connection(peer_ip: str, mode: str = "SPEAKER", enabled: bool = True, 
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
    async def configure_sxp_global_settings(enabled: bool = True, default_password: str = "", 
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
            "gui_link": get_gui_link("trustsec/sxp/settings"),
            "recommendation": "Configure SXP settings via ISE CLI or GUI for persistent configuration"
        }
    
    @mcp.tool()
    async def delete_sxp_connection(connection_id: str) -> dict:
        """Delete an SXP connection.
        
        Args:
            connection_id: SXP connection ID to delete
        
        WARNING: This will stop IP-SGT exchange with the peer device.
        """
        return ise_api_raw(f"/ers/config/sxpconnections/{connection_id}", method="DELETE")
    
    @mcp.tool()
    async def get_sxp_connection_by_id(connection_id: str) -> dict:
        """Get detailed information about a specific SXP connection.
        
        Args:
            connection_id: SXP connection ID
        
        Returns: Connection details including peer IP, mode, status, and password configuration.
        """
        return ise_api(f"/ers/config/sxpconnections/{connection_id}")
    
    @mcp.tool()
    async def update_sxp_connection(connection_id: str, enabled: bool = None, 
                                    password: str = None, description: str = None) -> dict:
        """Update an existing SXP connection.
        
        Args:
            connection_id: SXP connection ID to update
            enabled: Enable or disable the connection
            password: Update MD5 password
            description: Update description
        
        Use cases:
        - Temporarily disable SXP connection for maintenance
        - Update password for security rotation
        - Update description for documentation
        """
        # Get current connection
        current = ise_api(f"/ers/config/sxpconnections/{connection_id}")
        conn = current.get("SxpConnection", {})
        
        # Update fields
        if enabled is not None:
            conn["enabled"] = enabled
        if password is not None:
            conn["password"] = password
            if "sxpVpn" not in conn:
                conn["sxpVpn"] = "DEFAULT"
        if description is not None:
            conn["description"] = description
        
        data = {"SxpConnection": conn}
        return ise_api(f"/ers/config/sxpconnections/{connection_id}", method="PUT", data=data)
    
    @mcp.tool()
    async def get_sxp_troubleshooting_guide() -> dict:
        """Get SXP troubleshooting guide with common issues and CLI commands.
        
        Returns comprehensive SXP troubleshooting information.
        """
        return {
            "sxp_overview": {
                "protocol": "TCP port 64999",
                "purpose": "Distribute IP-to-SGT bindings across network devices",
                "modes": {
                    "SPEAKER": "ISE sends bindings to device (most common)",
                    "LISTENER": "ISE receives bindings from device",
                    "BOTH": "Bidirectional exchange"
                }
            },
            "common_issues": {
                "connection_not_establishing": {
                    "check": [
                        "Verify TCP 64999 is open on firewall",
                        "Check IP addresses match on both sides",
                        "Verify SXP is enabled globally on ISE",
                        "Confirm passwords match (if configured)"
                    ],
                    "cli_verify": "show sxp connections"
                },
                "bindings_not_syncing": {
                    "check": [
                        "Verify SXP connection shows 'On'",
                        "Check binding timeout settings",
                        "Ensure reconciliation period is reasonable",
                        "Verify network device has bindings to send (if LISTENER)"
                    ],
                    "cli_verify": "show sxp connections brief"
                },
                "authentication_failures": {
                    "check": [
                        "Passwords must match exactly on both sides",
                        "Password is case-sensitive",
                        "Use MD5 password authentication"
                    ],
                    "fix": "Update password using update_sxp_connection()"
                }
            },
            "cli_commands": {
                "check_status": "show sxp connections",
                "check_bindings": "show sxp connections brief",
                "enable_debug": "debug sxp all",
                "verify_global": "show running-config | include sxp"
            },
            "gui_navigation": {
                "connections": {
                    "path": "Work Centers > TrustSec > Components > SXP > SXP Devices",
                    "url": get_gui_link("trustsec/sxp/devices"),
                    "description": "View and manage SXP connections"
                },
                "settings": {
                    "path": "Work Centers > TrustSec > Components > SXP > Settings",
                    "url": get_gui_link("trustsec/sxp/settings"),
                    "description": "Configure global SXP settings"
                },
                "bindings": {
                    "path": "Work Centers > TrustSec > Components > IP SGT Static Mapping",
                    "url": get_gui_link("trustsec/ip_sgt_mapping"),
                    "description": "View IP-SGT bindings distributed via SXP"
                }
            },
            "best_practices": {
                "use_passwords": "Always configure MD5 passwords for security",
                "speaker_mode": "Use SPEAKER mode for ISE → Device (most common)",
                "monitor_connections": "Regularly check connection status in GUI or CLI",
                "binding_timeout": "Set to 0 for never expire, or 120-300 seconds for cleanup",
                "reconcile_period": "Default 120 seconds is recommended"
            },
            "integration_with_aci": {
                "note": "SXP is legacy - use pxGrid for ISE-ACI integration",
                "modern_approach": "pxGrid provides real-time session data to ACI",
                "when_to_use_sxp": "Only for non-ACI network devices (campus switches/routers)",
                "reference": "Use get_pxgrid_status() for ACI integration"
            }
        }
