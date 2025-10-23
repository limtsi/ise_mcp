# Cisco ISE MCP Quickstart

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
.venv/bin/python main_prod.py
```

Expected output:
```
╭────────────────────────────────────────╮
│        FastMCP  2.0                    │
│  🖥️  Server name: Cisco ISE MCP        │
│  🏎️  FastMCP version: 2.12.5           │
╰────────────────────────────────────────╯
```

## 4. Claude Desktop Integration

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ise-mcp-prod": {
      "command": "/Applications/MCP/ISE_MCP/.venv/bin/python",
      "args": ["/Applications/MCP/ISE_MCP/main_prod.py"]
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
Show me ISE system summary
List all network devices
Get ISE troubleshooting guide
```

## 🎯 24 Available Tools

### System & Health (3)
- `get_ise_health` - Node health and version
- `get_deployment_nodes` - Deployment nodes
- `get_system_summary` - System overview with GUI links

### Network Devices (5)
- `get_network_devices` - List all NADs
- `get_network_device_by_id` - Device details
- `add_network_device` - Add new device
- `get_network_device_groups` - Device groups
- `search_devices_by_name` - Search by name

### Endpoints (5)
- `get_endpoints` - List all endpoints
- `get_endpoint_by_id` - Endpoint details
- `get_endpoint_by_mac` - Search by MAC address
- `get_endpoint_groups` - Endpoint groups
- `search_endpoints_by_identity_group` - Search by group

### Identity & Users (2)
- `get_identity_groups` - User identity groups
- `get_internal_users` - Internal users

### Policy Management (2)
- `get_authorization_profiles` - Authorization profiles
- `get_downloadable_acls` - Downloadable ACLs

### Guest Services (2)
- `get_guest_users` - Guest users
- `get_guest_types` - Guest types

### Profiling (1)
- `get_profiler_profiles` - Profiler profiles

### Security (2)
- `get_sxp_connections` - SXP connections
- `get_security_groups` - Security Group Tags

### Troubleshooting (1)
- `get_troubleshooting_guide` - Comprehensive guide with GUI links

## 🔧 Common Commands

```
# System Overview
"Show me ISE system summary"
"What's the ISE version?"

# Network Devices
"List all network devices"
"Search for device named 'switch'"
"Add network device named Core-Switch with IP 10.1.1.1"

# Endpoints
"List all endpoints"
"Search for endpoint with MAC AA:BB:CC:DD:EE:FF"
"Show me endpoints in group Guest"

# Troubleshooting
"Get ISE troubleshooting guide"
"Where do I check authentication failures?"

# Policy & Security
"List all authorization profiles"
"Show me security groups"
"List downloadable ACLs"
```

## ⚠️ Important Notes

### What ISE ERS API Provides:
✅ Configuration management
✅ Inventory queries
✅ Policy management
✅ User and endpoint data

### Not Available via ERS API:
❌ Real-time authentication logs → Use ISE GUI
❌ Active sessions → Use ISE GUI
❌ System alarms → Use ISE GUI
❌ Performance metrics → Use ISE GUI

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

See **INSTALLATION_GUIDE.md** for full documentation.
