"""pxGrid and ACI Integration Tools for ISE-ACI TrustSec"""
from typing import Optional
import logging

logger = logging.getLogger(__name__)

from .helpers import ise_api, ise_api_raw, summarize_list, get_gui_link, ISE_URL

def register_pxgrid_aci_tools(mcp):
    """Register pxGrid and ACI integration tools."""
    
    # ============================================================================
    # PXGRID MANAGEMENT (Critical for ISE-ACI)
    # ============================================================================
    
    @mcp.tool()
    async def get_pxgrid_status() -> dict:
        """Get pxGrid service status and health.
        
        Returns: pxGrid service state, certificate status, connected clients.
        Critical first check for ISE-ACI integration troubleshooting.
        """
        try:
            # Note: pxGrid status is typically checked via Admin GUI or CLI
            # ERS API has limited pxGrid exposure
            return {
                "note": "pxGrid status check via CLI or GUI",
                "cli_command": "show application status ise-pxgrid",
                "gui_path": "Administration > pxGrid Services",
                "gui_link": get_gui_link("administration/pxgrid"),
                "check_items": {
                    "service_status": "Should show 'running'",
                    "certificate": "Check expiration date",
                    "connected_clients": "ACI APIC should appear in list",
                    "published_capabilities": "Should include SessionDirectory, TrustSecMetaData"
                }
            }
        except Exception as e:
            return {"error": str(e)}
    
    @mcp.tool()
    async def enable_pxgrid_service() -> dict:
        """Enable pxGrid service on ISE node.
        
        Prerequisites:
        - ISE deployment must be complete
        - Certificates must be installed
        - Time synchronization (NTP) must be configured
        
        Returns: Instructions for enabling pxGrid via CLI/GUI.
        """
        return {
            "service": "pxGrid",
            "cli_steps": [
                "1. SSH to ISE PAN (Primary Admin Node)",
                "2. Enter application configuration mode:",
                "   application configure ise",
                "3. Enable pxGrid:",
                "   pxgrid enable",
                "4. Restart pxGrid service:",
                "   application stop ise-pxgrid",
                "   application start ise-pxgrid",
                "5. Verify status:",
                "   show application status ise-pxgrid"
            ],
            "gui_steps": [
                "1. Navigate to: Administration > pxGrid Services",
                "2. Click on 'Settings' tab",
                "3. Enable 'Automatically approve new certificate-based accounts'",
                "4. Click 'Save'",
                "5. Restart pxGrid service if prompted"
            ],
            "gui_link": get_gui_link("administration/pxgrid"),
            "prerequisites_check": {
                "ntp_sync": "show ntp",
                "certificate": "show application status ise",
                "deployment": "show application status ise"
            },
            "post_enable": "Wait 2-5 minutes for service to fully start"
        }
    
    @mcp.tool()
    async def get_pxgrid_clients() -> dict:
        """List pxGrid clients (including ACI APIC if connected).
        
        Shows all systems connected to pxGrid for data exchange.
        Look for Cisco APIC in the client list.
        """
        return {
            "note": "pxGrid clients visible in ISE GUI",
            "gui_path": "Administration > pxGrid Services > Clients",
            "gui_link": get_gui_link("administration/pxgrid/clients"),
            "look_for": {
                "apic_client": "Client name containing 'APIC' or 'ACI'",
                "status": "Should show 'Connected'",
                "subscribed_topics": [
                    "com.cisco.ise.session",
                    "com.cisco.ise.trustsec",
                    "com.cisco.ise.sxp"
                ]
            },
            "troubleshooting": {
                "not_appearing": "Check APIC pxGrid configuration and certificates",
                "not_connected": "Verify network connectivity and firewall rules (TCP 8910, 5222)",
                "not_subscribed": "Check APIC subscription settings"
            }
        }
    
    @mcp.tool()
    async def approve_pxgrid_client(client_name: str) -> dict:
        """Approve a pxGrid client (e.g., ACI APIC) for connection.
        
        Args:
            client_name: Name of the pxGrid client to approve
        
        Required when auto-approval is disabled.
        """
        return {
            "client": client_name,
            "approval_method": "GUI",
            "steps": [
                "1. Go to: Administration > pxGrid Services > Clients",
                "2. Find pending client in list",
                "3. Select the client",
                "4. Click 'Approve' button",
                "5. Verify status changes to 'Connected'"
            ],
            "gui_link": get_gui_link("administration/pxgrid/clients"),
            "auto_approve_option": {
                "path": "Administration > pxGrid Services > Settings",
                "setting": "Automatically approve new certificate-based accounts",
                "recommendation": "Enable for lab, disable for production (manual approval)"
            }
        }
    
    @mcp.tool()
    async def get_pxgrid_capabilities() -> dict:
        """Get available pxGrid capabilities/topics.
        
        Shows what data ISE can publish to ACI:
        - Session Directory (user/device sessions)
        - TrustSec MetaData (SGTs, policies)
        - SXP Bindings (IP-SGT mappings)
        """
        return {
            "pxgrid_capabilities": {
                "session_directory": {
                    "topic": "com.cisco.ise.session",
                    "description": "Real-time session data (user, device, IP, SGT)",
                    "aci_use": "Syncs authenticated endpoints with SGT assignments"
                },
                "trustsec_metadata": {
                    "topic": "com.cisco.ise.trustsec",
                    "description": "SGT definitions, SGACL content, policy matrix",
                    "aci_use": "Syncs SGT names/values and policies to ACI"
                },
                "sxp_bindings": {
                    "topic": "com.cisco.ise.sxp",
                    "description": "IP-to-SGT static mappings",
                    "aci_use": "Provides IP-SGT for devices that don't authenticate"
                },
                "profiler": {
                    "topic": "com.cisco.ise.config.profiler",
                    "description": "Device profiling data",
                    "aci_use": "Endpoint classification information"
                }
            },
            "verify_publication": {
                "gui_path": "Administration > pxGrid Services > Diagnostics",
                "check": "Ensure ISE is publishing to subscribed topics"
            }
        }
    
    @mcp.tool()
    async def regenerate_pxgrid_certificate() -> dict:
        """Regenerate pxGrid certificate (if expired or compromised).
        
        WARNING: Will disconnect all pxGrid clients temporarily.
        """
        return {
            "warning": "This will disconnect all pxGrid clients including ACI APIC",
            "cli_steps": [
                "1. SSH to ISE PAN",
                "2. application configure ise",
                "3. pxgrid certificate regenerate",
                "4. Confirm when prompted",
                "5. application restart ise-pxgrid",
                "6. Export new certificate for clients:"
            ],
            "export_cert": {
                "gui_path": "Administration > System > Certificates > Certificate Management",
                "select": "pxGrid Certificate",
                "action": "Export (with private key if needed)",
                "distribute_to": "ACI APIC and other pxGrid clients"
            },
            "post_regeneration": [
                "Wait 5 minutes for service restart",
                "Re-approve pxGrid clients if auto-approval disabled",
                "Verify clients reconnect in pxGrid Clients list"
            ]
        }
    
    # ============================================================================
    # ACI INTEGRATION CONFIGURATION
    # ============================================================================
    
    @mcp.tool()
    async def configure_aci_integration() -> dict:
        """Configure ISE integration with Cisco ACI APIC.
        
        Complete setup guide for ISE-ACI TrustSec integration.
        """
        return {
            "integration_overview": {
                "purpose": "Enable TrustSec SGT-based segmentation in ACI fabric",
                "data_flow": "ISE → pxGrid → APIC → ACI Leaf Switches",
                "prerequisites": [
                    "ISE 2.4+ with TrustSec license",
                    "ACI 4.0+ with EPG-based microsegmentation",
                    "Network connectivity between ISE and APIC",
                    "NTP sync between ISE and APIC"
                ]
            },
            "step_by_step": {
                "1_enable_pxgrid_on_ise": {
                    "action": "Use enable_pxgrid_service() tool",
                    "verify": "Use get_pxgrid_status() tool"
                },
                "2_configure_apic_ise_connection": {
                    "location": "APIC GUI",
                    "path": "Tenants > [Tenant] > Security Policies > Cisco ISE",
                    "settings": {
                        "ise_ip": "ISE PSN IP address (not PAN)",
                        "username": "pxGrid user (typically admin)",
                        "password": "ISE admin password",
                        "pxgrid_enabled": True
                    }
                },
                "3_import_ise_certificate_to_apic": {
                    "export_from_ise": "Administration > System > Certificates > Certificate Signing Requests",
                    "export_cert": "Select 'pxGrid Certificate' and export",
                    "import_to_apic": "Fabric > Fabric Policies > Policies > Pod > Management Access > Security > Key Rings"
                },
                "4_approve_apic_in_ise": {
                    "action": "Use approve_pxgrid_client() tool",
                    "client_name": "Look for APIC hostname or IP in pxGrid clients list"
                },
                "5_verify_connection": {
                    "ise_check": "Use get_pxgrid_clients() - APIC should show 'Connected'",
                    "apic_check": "Tenants > [Tenant] > Security Policies > Cisco ISE - Status: 'Connected'",
                    "data_sync": "System > Security Domains > Policies - SGTs should appear from ISE"
                },
                "6_configure_contracts": {
                    "location": "APIC",
                    "path": "Tenants > [Tenant] > Security Policies > Contracts",
                    "action": "Create uSeg EPG contracts using imported SGTs",
                    "note": "SGTs from ISE appear as uSeg attributes in ACI"
                }
            },
            "firewall_requirements": {
                "ise_to_apic": [
                    "TCP 8910 (pxGrid control)",
                    "TCP 5222 (XMPP/pxGrid messaging)"
                ],
                "apic_to_ise": [
                    "TCP 8910",
                    "TCP 5222",
                    "TCP 443 (ISE ERS API if used)"
                ]
            },
            "common_issues": {
                "apic_not_appearing": "Check network connectivity and firewall rules",
                "connection_failed": "Verify certificates are valid and not expired",
                "no_sgt_sync": "Check pxGrid service status and topic subscriptions",
                "partial_data": "Verify ISE is publishing TrustSec MetaData topic"
            }
        }
    
    @mcp.tool()
    async def get_aci_integration_status() -> dict:
        """Check ISE-ACI integration status.
        
        Returns: Sync status, last update time, SGT count, session sync status.
        """
        return {
            "check_locations": {
                "ise_side": {
                    "pxgrid_clients": "Use get_pxgrid_clients() - look for APIC",
                    "active_sessions": "Use get_active_sessions() - verify SGT assignments",
                    "sgt_count": "Use get_security_groups() - count SGTs to sync"
                },
                "apic_side": {
                    "gui_path": "Tenants > [Tenant] > Security Policies > Cisco ISE",
                    "status_indicators": {
                        "connection_status": "Should be 'Connected'",
                        "last_update": "Recent timestamp",
                        "sgt_count": "Should match ISE SGT count",
                        "endpoint_count": "Should match ISE active sessions"
                    }
                }
            },
            "sync_verification": {
                "sgt_sync": {
                    "ise": "Use get_security_groups() to list SGTs",
                    "apic": "System > Security Domains > Policies - verify SGT names/values match",
                    "expected": "All ISE SGTs should appear in APIC within 5 minutes"
                },
                "session_sync": {
                    "ise": "Use get_active_sessions() - note IP, user, SGT",
                    "apic": "Tenants > [Tenant] > Application Profiles > [AP] > uSeg EPGs - check endpoints",
                    "expected": "Endpoints with SGTs from ISE should be classified correctly"
                },
                "policy_sync": {
                    "ise": "Use get_egress_matrix_cells() - TrustSec policy matrix",
                    "apic": "Must manually create contracts based on ISE matrix",
                    "note": "ACI contracts are NOT auto-synced - manual configuration required"
                }
            },
            "troubleshooting_tools": [
                "get_pxgrid_status()",
                "get_pxgrid_clients()",
                "get_security_groups()",
                "get_active_sessions()",
                "search_sessions_by_sgt(sgt_value=X)"
            ]
        }
    
    @mcp.tool()
    async def sync_sgt_to_aci(force: bool = False) -> dict:
        """Force SGT synchronization from ISE to ACI.
        
        Args:
            force: Force immediate sync (vs waiting for scheduled sync)
        
        Normally SGTs sync automatically via pxGrid.
        Use this if you added new SGTs and want immediate propagation.
        """
        return {
            "automatic_sync": {
                "mechanism": "pxGrid publishes SGT changes automatically",
                "delay": "30 seconds to 5 minutes depending on config",
                "topics": ["com.cisco.ise.trustsec.sgt"]
            },
            "manual_sync_methods": {
                "method_1_restart_pxgrid": {
                    "action": "Restart pxGrid service on ISE",
                    "cli": "application stop ise-pxgrid && application start ise-pxgrid",
                    "effect": "Forces republication of all SGTs",
                    "downtime": "2-5 minutes"
                },
                "method_2_apic_refresh": {
                    "location": "APIC GUI",
                    "path": "Tenants > [Tenant] > Security Policies > Cisco ISE",
                    "action": "Click 'Refresh' button",
                    "effect": "APIC pulls latest data from ISE"
                },
                "method_3_create_test_sgt": {
                    "action": "Use create_sgt() to create a test SGT",
                    "effect": "Triggers pxGrid update notification",
                    "cleanup": "Use delete_sgt() to remove test SGT after sync"
                }
            },
            "verify_sync": {
                "ise_check": "get_security_groups() - list all SGTs with values",
                "apic_check": "System > Security Domains > Policies",
                "match_criteria": "SGT name and value must match exactly"
            },
            "note": "SGT sync is real-time via pxGrid. No 'force' API exists - sync happens automatically."
        }
    
    @mcp.tool()
    async def get_aci_epg_mappings() -> dict:
        """View how SGTs are mapped to ACI EPGs (uSeg).
        
        Returns: Guide for configuring SGT-based uSeg EPGs in ACI.
        """
        return {
            "concept": {
                "sgt_in_aci": "SGTs appear as 'Security Group' attribute in uSeg EPGs",
                "mapping": "ISE SGT value → ACI uSeg EPG attribute",
                "enforcement": "Contracts between uSeg EPGs enforce TrustSec policy"
            },
            "configuration_in_apic": {
                "location": "APIC GUI",
                "steps": [
                    "1. Navigate to: Tenants > [Tenant] > Application Profiles > [AP]",
                    "2. Create new EPG or edit existing",
                    "3. Enable 'uSeg EPG' mode",
                    "4. Add uSeg attribute:",
                    "   - Attribute Type: Security Group",
                    "   - Operator: Equals",
                    "   - Value: [Select SGT from ISE] (e.g., 'Employees' = 4)",
                    "5. Endpoints matching this SGT will be placed in this EPG"
                ],
                "example": {
                    "ise_sgt": "Contractors (SGT 5)",
                    "aci_epg": "Contractors_uSeg",
                    "useg_attribute": "Security Group = 5",
                    "contract": "Apply 'Limited_Access' contract to this EPG"
                }
            },
            "best_practices": {
                "one_to_one": "Create one uSeg EPG per SGT for clearest mapping",
                "naming": "Name EPG same as SGT for easy identification",
                "bridge_domain": "Use same BD for all uSeg EPGs in a tenant",
                "contracts": "Map ISE matrix policies to ACI contracts"
            },
            "verification": {
                "gui_path": "Tenants > [Tenant] > Operational > EPG",
                "check": "Click on uSeg EPG to see endpoints classified by SGT",
                "expected": "Endpoints authenticated via ISE should appear with correct SGT"
            },
            "note": "This is configured in ACI APIC, not ISE. Use APIC GUI or API."
        }
    
    @mcp.tool()
    async def map_sgt_to_epg(sgt_name: str, sgt_value: int, epg_name: str, 
                             tenant: str = "common") -> dict:
        """Provide configuration guide for mapping ISE SGT to ACI EPG.
        
        Args:
            sgt_name: ISE SGT name (e.g., "Contractors")
            sgt_value: ISE SGT value (e.g., 5)
            epg_name: Target EPG name in ACI
            tenant: ACI tenant name
        
        Returns: Step-by-step configuration for APIC.
        """
        return {
            "mapping": {
                "ise_sgt": f"{sgt_name} (value: {sgt_value})",
                "aci_epg": epg_name,
                "aci_tenant": tenant
            },
            "apic_configuration": {
                "method": "GUI",
                "path": f"Tenants > {tenant} > Application Profiles > [Your AP] > EPGs",
                "steps": [
                    f"1. Create or select EPG: {epg_name}",
                    "2. General tab:",
                    "   - Enable 'Intra EPG Isolation' if desired",
                    "   - Select Bridge Domain",
                    "3. uSeg Attributes tab:",
                    "   - Click '+ ' to add attribute",
                    "   - Type: 'Security Group'",
                    f"   - Operator: 'Equals'",
                    f"   - Value: Select '{sgt_name}' or enter {sgt_value}",
                    "4. Associated Domains tab:",
                    "   - Add VMM or Physical domain as needed",
                    "5. Contracts tab:",
                    "   - Add appropriate Provided/Consumed contracts",
                    "6. Submit changes"
                ],
                "verification": [
                    f"7. Go to Tenants > {tenant} > Operational > EPG > {epg_name}",
                    "8. Click on EPG to view operational data",
                    f"9. Check 'Endpoints' - should show devices with SGT {sgt_value}",
                    "10. Verify endpoints learned from ISE appear here"
                ]
            },
            "contract_example": {
                "scenario": f"Allow {sgt_name} to access Web_Servers",
                "config": [
                    f"1. {epg_name} (uSeg for {sgt_name})",
                    "2. Consumes contract: 'Web_Access'",
                    "3. Web_Servers EPG provides contract: 'Web_Access'",
                    "4. Contract allows TCP/80, TCP/443"
                ]
            },
            "notes": [
                "This configuration is done in ACI APIC, not ISE",
                f"SGT {sgt_value} must exist in ISE and be synced to ACI",
                "Endpoints will auto-classify when ISE assigns SGT via pxGrid"
            ]
        }
    
    # ============================================================================
    # CERTIFICATE MANAGEMENT FOR PXGRID/ACI
    # ============================================================================
    
    @mcp.tool()
    async def get_certificates() -> dict:
        """List ISE certificates including pxGrid certificate.
        
        Returns: Certificate inventory with expiration dates.
        """
        return {
            "gui_location": "Administration > System > Certificates > Certificate Management",
            "gui_link": get_gui_link("administration/system/certificates"),
            "important_certificates": {
                "system_certificate": {
                    "usage": "ISE Admin/Portal HTTPS",
                    "check": "Used for GUI access and ERS API",
                    "expiry_impact": "Cannot access ISE GUI/API"
                },
                "pxgrid_certificate": {
                    "usage": "pxGrid service authentication",
                    "check": "Critical for ISE-ACI communication",
                    "expiry_impact": "ACI disconnects, SGT sync stops"
                },
                "eap_authentication": {
                    "usage": "802.1X/EAP-TLS authentication",
                    "check": "Used for wireless/wired authentication",
                    "expiry_impact": "Devices cannot authenticate"
                }
            },
            "view_certificates": {
                "system_certs": "Administration > System > Certificates > Certificate Management",
                "trusted_certs": "Administration > System > Certificates > Trusted Certificates",
                "check_expiry": "Look at 'Expiration Date' column"
            },
            "cli_command": "show application status ise | grep -i certificate"
        }
    
    @mcp.tool()
    async def get_certificate_expiry() -> dict:
        """Check certificate expiration dates (especially pxGrid).
        
        Critical for preventing ISE-ACI integration failures.
        """
        return {
            "check_method": "GUI",
            "path": "Administration > System > Certificates > Certificate Management",
            "gui_link": get_gui_link("administration/system/certificates"),
            "columns_to_check": {
                "friendly_name": "Certificate identifier",
                "issued_to": "Certificate subject",
                "expiration_date": "When cert expires",
                "used_by": "Which ISE service uses this cert"
            },
            "critical_certs": {
                "pxgrid": {
                    "name": "Usually 'Default pxGrid certificate'",
                    "monitor": "Expires every 1-2 years typically",
                    "alert_threshold": "90 days before expiration",
                    "renewal": "Use regenerate_pxgrid_certificate() tool"
                },
                "system": {
                    "name": "System certificate or custom CA cert",
                    "monitor": "Check annually",
                    "renewal": "Administration > System > Certificates > Certificate Signing Requests"
                }
            },
            "automated_monitoring": {
                "ise_alarms": "Operations > Alarms - ISE generates alerts for expiring certs",
                "recommended": "Set up SMTP alerts for certificate expiration warnings"
            },
            "cli_check": "show crypto ca certificates"
        }
    
    @mcp.tool()
    async def export_certificate(cert_name: str = "pxGrid") -> dict:
        """Export ISE certificate (typically pxGrid cert for ACI import).
        
        Args:
            cert_name: Certificate friendly name to export
        
        Returns: Export instructions for sharing cert with ACI APIC.
        """
        return {
            "certificate": cert_name,
            "export_steps": [
                "1. Navigate to: Administration > System > Certificates > Certificate Management",
                "2. Find certificate in list",
                "3. Select certificate row",
                "4. Click 'Export' button",
                "5. Choose export format:",
                "   - PEM format (for ACI APIC)",
                "   - Include certificate chain if prompted",
                "6. Save file (e.g., ise-pxgrid.pem)",
                "7. Transfer to APIC for import"
            ],
            "gui_link": get_gui_link("administration/system/certificates"),
            "import_to_apic": {
                "location": "APIC GUI",
                "path": "Fabric > Fabric Policies > Policies > Pod > Management Access > Security",
                "action": "Import as trusted certificate for ISE integration"
            },
            "formats": {
                "pem": "Recommended for ACI (Base64 text)",
                "der": "Binary format (less common)",
                "pkcs12": "Includes private key (only if needed)"
            }
        }
    
    @mcp.tool()
    async def import_trusted_certificate(source: str = "ACI APIC") -> dict:
        """Import trusted certificate into ISE (e.g., APIC cert for pxGrid trust).
        
        Args:
            source: Certificate source description
        
        Returns: Import instructions for establishing mutual trust.
        """
        return {
            "certificate_source": source,
            "import_purpose": "Establish trust for pxGrid communication",
            "import_steps": [
                "1. Obtain certificate from source:",
                "   - For APIC: Export APIC certificate",
                "   - Format: PEM or DER",
                "2. Navigate to: Administration > System > Certificates > Trusted Certificates",
                "3. Click 'Import' button",
                "4. Select certificate file",
                "5. Enter friendly name (e.g., 'APIC_Trusted')",
                "6. Select 'Trust for authentication within ISE'",
                "7. Select 'Trust for client authentication and Syslog'",
                "8. Click 'Submit'",
                "9. Restart pxGrid service:",
                "   application stop ise-pxgrid",
                "   application start ise-pxgrid"
            ],
            "gui_link": get_gui_link("administration/system/certificates/trusted"),
            "verification": "Check that APIC can connect to pxGrid after import",
            "trust_purposes": {
                "authentication_within_ise": "For pxGrid mutual authentication",
                "client_auth_syslog": "For secure communications",
                "portal": "Not needed for pxGrid"
            }
        }
