"""TrustSec Security Group and Policy Management Tools"""
from typing import Optional
import logging

logger = logging.getLogger(__name__)

from .helpers import ise_api, ise_api_raw, summarize_list, get_gui_link

def register_trustsec_tools(mcp):
    """Register all TrustSec management tools."""
    
    # ============================================================================
    # SECURITY GROUP TAG (SGT) MANAGEMENT
    # ============================================================================
    
    @mcp.tool()
    async def get_security_groups(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
        """List all security groups (SGTs). Set raw=true to return full ERS payload."""
        resp = ise_api("/ers/config/sgt")
        return resp if raw else summarize_list(resp, fields=fields, limit=limit)
    
    @mcp.tool()
    async def get_sgt_by_id(sgt_id: str) -> dict:
        """Get detailed information about a specific SGT by ID.
        
        Returns: name, value (tag number), description, generation ID
        """
        return ise_api(f"/ers/config/sgt/{sgt_id}")
    
    @mcp.tool()
    async def get_sgt_by_name(sgt_name: str) -> dict:
        """Search for SGT by name.
        
        Args:
            sgt_name: SGT name (e.g., "Employees", "Contractors", "Quarantine")
        """
        return ise_api(f"/ers/config/sgt/name/{sgt_name}")
    
    @mcp.tool()
    async def create_sgt(name: str, value: int, description: str = "") -> dict:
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
    async def update_sgt(sgt_id: str, name: str = None, description: str = None) -> dict:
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
    async def delete_sgt(sgt_id: str) -> dict:
        """Delete a Security Group Tag.
        
        WARNING: Cannot delete if SGT is:
        - Used in authorization policies
        - Referenced in TrustSec matrix
        - Assigned to active sessions
        """
        return ise_api_raw(f"/ers/config/sgt/{sgt_id}", method="DELETE")
    
    @mcp.tool()
    async def get_sgt_by_value(sgt_value: int) -> dict:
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
    async def get_default_sgts() -> dict:
        """Get ISE's built-in default SGTs.
        
        Returns reserved SGTs like:
        - Unknown (0)
        - TrustSec_Devices (2)
        - Employees (4)
        - Quarantine (255)
        """
        return ise_api("/ers/config/sgt?filter=isDefault.EQ.true")
    
    # ============================================================================
    # SECURITY GROUP ACL (SGACL) MANAGEMENT
    # ============================================================================
    
    @mcp.tool()
    async def get_sgacls(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
        """List all Security Group ACLs (SGACLs).
        
        SGACLs define WHAT access is permitted between SGTs.
        Examples: Permit_IP, Deny_IP, HTTPS_Only, Database_Access
        """
        resp = ise_api("/ers/config/sgacl")
        return resp if raw else summarize_list(resp, fields=fields, limit=limit)
    
    @mcp.tool()
    async def get_sgacl_by_id(sgacl_id: str) -> dict:
        """Get detailed SGACL information including ACL content.
        
        Shows the actual access control entries (ACEs) that define permitted traffic.
        """
        return ise_api(f"/ers/config/sgacl/{sgacl_id}")
    
    @mcp.tool()
    async def get_sgacl_by_name(sgacl_name: str) -> dict:
        """Search for SGACL by name.
        
        Args:
            sgacl_name: SGACL name (e.g., "Permit_IP", "HTTPS_Only")
        """
        return ise_api(f"/ers/config/sgacl/name/{sgacl_name}")
    
    @mcp.tool()
    async def create_sgacl(name: str, description: str, ip_version: str, acl_content: str) -> dict:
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
    async def update_sgacl(sgacl_id: str, acl_content: str = None, description: str = None) -> dict:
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
    async def delete_sgacl(sgacl_id: str) -> dict:
        """Delete a Security Group ACL.
        
        WARNING: Cannot delete if SGACL is referenced in TrustSec matrix cells.
        """
        return ise_api_raw(f"/ers/config/sgacl/{sgacl_id}", method="DELETE")
    
    # ============================================================================
    # TRUSTSEC EGRESS POLICY MATRIX
    # ============================================================================
    
    @mcp.tool()
    async def get_egress_matrix_cells(limit: int = 100, fields: list | None = None, raw: bool = False) -> dict:
        """Get the complete TrustSec egress policy matrix.
        
        The matrix defines access control between all SGT pairs:
        Source SGT → Destination SGT = Action (PERMIT/DENY/SGACL)
        
        This IS your Zero Trust policy. Essential for audit and compliance.
        """
        resp = ise_api("/ers/config/egressmatrixcell")
        return resp if raw else summarize_list(resp, fields=fields, limit=limit)
    
    @mcp.tool()
    async def get_matrix_cell(source_sgt_id: str, dest_sgt_id: str) -> dict:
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
    async def get_matrix_cells_for_sgt(sgt_id: str, direction: str = "source") -> dict:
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
    async def create_matrix_cell(source_sgt_id: str, dest_sgt_id: str, sgacl_id: str = None, 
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
    async def update_matrix_cell(cell_id: str, sgacl_id: str = None, default_rule: str = None, 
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
    async def delete_matrix_cell(cell_id: str) -> dict:
        """Delete a matrix cell (remove explicit policy).
        
        After deletion, traffic reverts to default egress policy (catch-all).
        Typically used to return to default DENY.
        """
        return ise_api_raw(f"/ers/config/egressmatrixcell/{cell_id}", method="DELETE")
    
    @mcp.tool()
    async def get_default_egress_policy() -> dict:
        """Get the default catch-all egress policy.
        
        This policy applies when no explicit matrix cell exists.
        Best practice: Set to DENY_IP for Zero Trust.
        """
        # The default policy is typically a special matrix cell with source=ANY, dest=ANY
        return ise_api("/ers/config/egressmatrixcell?filter=sourceSgtId.EQ.ANY")
    
    # ============================================================================
    # IP-SGT STATIC MAPPINGS
    # ============================================================================
    
    @mcp.tool()
    async def get_sgt_mappings(limit: int = 50, fields: list | None = None, raw: bool = False) -> dict:
        """List all IP-to-SGT static mappings.
        
        Used for devices that can't authenticate (printers, IoT, legacy systems).
        Maps IP address/subnet → SGT for TrustSec policy enforcement.
        """
        resp = ise_api("/ers/config/sgtmapping")
        return resp if raw else summarize_list(resp, fields=fields, limit=limit)
    
    @mcp.tool()
    async def create_sgt_mapping(ip_address: str, sgt_id: str, vrf: str = "DEFAULT", 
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
    async def delete_sgt_mapping(mapping_id: str) -> dict:
        """Delete a static IP-to-SGT mapping.
        
        Device will no longer have SGT assigned via static mapping.
        """
        return ise_api_raw(f"/ers/config/sgtmapping/{mapping_id}", method="DELETE")
    
    @mcp.tool()
    async def search_mappings_by_subnet(subnet: str) -> dict:
        """Search for IP-SGT mappings within a subnet.
        
        Args:
            subnet: Subnet to search (e.g., "10.1.100.0/24")
        
        Useful for finding all static mappings in a network segment.
        """
        return ise_api(f"/ers/config/sgtmapping?filter=ip.CONTAINS.{subnet}")
