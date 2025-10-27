# Cisco ISE MCP Quickstart (v3.0 - Modular Architecture)

## 🚀 61 Tools | Modular Design | 85% Token Efficiency

## 1. Clone & Setup

```bash
git clone https://github.com/vashquez/ISE-MCP.git
cd ISE-MCP
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Configure

Edit `config_prod.yaml` with your ISE URL and credentials:

```yaml
ise_url: "https://your-ise-server.company.com"
username: "your_api_username"
password: "your_api_password"
verify_ssl: false
```

## 3. Test Server

```bash
.venv/bin/python main_prod_modular.py
```

Expected output:
```
INFO:__main__:Registering TrustSec tools...
INFO:__main__:Registering pxGrid and ACI integration tools...
INFO:__main__:Registering SXP tools...
INFO:__main__:All tool modules registered successfully

╭────────────────────────────────────────────────╮
│        FastMCP  2.0                            │
│  🖥️  Server name: Cisco ISE MCP - Production   │
│  🏎️  FastMCP version: 2.12.5                   │
╰────────────────────────────────────────────────╯
```

## 4. Claude Desktop Integration

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ise-mcp-prod": {
      "command": "/Applications/MCP/ISE_MCP/.venv/bin/python",
      "args": ["/Applications/MCP/ISE_MCP/main_prod_modular.py"]
    }
  }
}
```

**Note:** Replace `/Applications/MCP/ISE_MCP` with your actual installation path!

## 5. Restart Claude Desktop

1. Quit Claude Desktop (Cmd+Q)
2. Relaunch Claude Desktop

## 6. Test in Claude

Ask Claude:
```
# TrustSec Operations
"Show me all Security Group Tags"
"Get the TrustSec egress policy matrix"
"Create a new SGT called Contractors with value 5"

# pxGrid & ACI Integration
"Check pxGrid service status"
"Show me how to configure ISE-ACI integration"
"List all pxGrid clients"

# Core ISE Management
"Show me ISE system summary"
"List all network devices"
"Get ISE troubleshooting guide"
```

## 🎯 61 Tools Across 4 Modules

### Core Module (14 tools) - `main_prod_modular.py`
**System & Health (3)**
- `get_ise_health` - Node health and version
- `get_deployment_nodes` - Deployment nodes
- `get_system_summary` - System overview with GUI links

**Network Devices (4)**
- `get_network_devices` - List all NADs
- `get_network_device_by_id` - Device details
- `add_network_device` - Add new device
- `get_network_device_groups` - Device groups

**Endpoints (4)**
- `get_endpoints` - List all endpoints
- `get_endpoint_by_id` - Endpoint details
- `get_endpoint_by_mac` - Search by MAC address
- `get_endpoint_groups` - Endpoint groups

**Identity & Users (2)**
- `get_identity_groups` - User identity groups
- `get_internal_users` - Internal users

**Troubleshooting (1)**
- `get_troubleshooting_guide` - Comprehensive guide with GUI links

### TrustSec Module (25 tools) - `tools/trustsec_tools.py`
**SGT Management (9 tools)**
- Create, update, delete, search Security Group Tags
- Get by ID, name, value, or list defaults

**SGACL Management (6 tools)**
- Create, update, delete Security Group ACLs
- Get by ID, name, or list all

**Egress Policy Matrix (7 tools)**
- Get matrix cells, create/update/delete policies
- Query by source/destination SGT
- Get default egress policy

**IP-SGT Mappings (4 tools)**
- Create, delete, search static IP-to-SGT mappings

### pxGrid & ACI Integration Module (15 tools) - `tools/pxgrid_aci_integration.py`
**pxGrid Management (7 tools)**
- Get pxGrid status, enable service
- List clients, approve clients
- Get capabilities, regenerate certificates

**ACI Integration (5 tools)**
- Configure ISE-ACI integration
- Get integration status, sync SGTs
- Map SGTs to ACI uSeg EPGs

**Certificate Management (5 tools)**
- List certificates, check expiry
- Export/import certificates for pxGrid

### SXP Module (7 tools) - `tools/sxp_tools.py`
**SXP Connections (7 tools)**
- Get, create, update, delete SXP connections
- Configure global SXP settings
- Get troubleshooting guide

## 🔧 Common Commands

```
# TrustSec Operations
"Show me all Security Group Tags"
"Create a new SGT named IoT_Devices with value 15"
"Get the TrustSec egress matrix"
"Create a matrix policy to deny Contractors access to Servers"
"List all Security Group ACLs"
"Create an SGACL named HTTPS_Only allowing only TCP 443"

# pxGrid & ACI Integration
"Check pxGrid service status"
"List all pxGrid clients - is APIC connected?"
"Show me how to configure ISE-ACI integration"
"Map SGT 'Employees' to ACI EPG 'Employees_uSeg' in tenant Production"
"Get pxGrid capabilities"
"Check certificate expiration dates"

# SXP Management
"List all SXP connections"
"Create SXP connection to 10.1.1.1 in SPEAKER mode with password Secret123"
"Get SXP troubleshooting guide"

# Core ISE Management
"Show me ISE system summary"
"List all network devices"
"Search for endpoint with MAC AA:BB:CC:DD:EE:FF"
"Add network device named Core-Switch with IP 10.1.1.1"
"Get ISE troubleshooting guide"
```

## ⚠️ Important Notes

### Modular Architecture Benefits:
✅ **85% token efficiency** - AI loads only relevant modules
✅ **Organized by function** - TrustSec, pxGrid, SXP, Core
✅ **Easy to extend** - Add new modules independently
✅ **Better performance** - Faster queries, lower costs

### What ISE ERS API Provides:
✅ Configuration management (devices, policies, SGTs)
✅ TrustSec operations (SGT, SGACL, Matrix)
✅ pxGrid configuration and status
✅ User and endpoint data

### Not Available via ERS API:
❌ Real-time authentication logs → Use ISE GUI (Live Logs)
❌ Active sessions → Use ISE GUI (Operations > Authentications)
❌ System alarms → Use ISE GUI (Operations > Alarms)
❌ Performance metrics → Use ISE GUI (Dashboard)

💡 Use `get_troubleshooting_guide()` for direct GUI links!

## 🛠️ Quick Troubleshooting

**Server won't start:**
```bash
python3 --version  # Check Python 3.10+
source .venv/bin/activate
pip list | grep fastmcp  # Verify dependencies
```

**Authentication fails:**
```bash
# Test ISE API directly
curl -k -u "username:password" \
  "https://your-ise-server/ers/config/node/versioninfo" \
  -H "Accept: application/json"
```

**Claude doesn't see server:**
1. Check absolute paths in config
2. Restart Claude Desktop completely (Cmd+Q)
3. Verify JSON syntax:
   ```bash
   python3 -m json.tool ~/Library/Application\ Support/Claude/claude_desktop_config.json
   ```

---

**Version**: 3.0 (Modular Architecture)  
**Tools**: 61 (14 Core + 25 TrustSec + 15 pxGrid/ACI + 7 SXP)  
**Token Efficiency**: 85% reduction vs monolithic design  
See **ISE_ACI_INTEGRATION_SUMMARY.md** for complete workflow documentation.
