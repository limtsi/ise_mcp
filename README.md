# Cisco ISE MCP Server
[![Zero Trust](https://img.shields.io/badge/Zero%20Trust-MVP%20Ready-blueviolet.svg)](https://developer.cisco.com/docs/identity-services-engine/latest/5g-openapi/)

## 🛡️ Zero Trust & Dynamic Access Control (NEW in v2.0)

**This MCP server now supports full Zero Trust segmentation and dynamic access control, powered by Cisco ISE TrustSec APIs.**

### 🔥 New Capabilities (MVP)

- **Session Monitoring (8 tools):** Real-time visibility into active sessions, endpoints, authentication status, and SGT-based searches
- **SGT Management (8 tools):** Create, update, delete, and search Security Group Tags (trust zones)
- **SGACL Management (6 tools):** Define, update, and delete Security Group ACLs for granular access control
- **TrustSec Policy Matrix (7 tools):** Enforce who can access what with egress matrix cell management
- **IP-SGT Mappings (4 tools):** Map non-802.1X devices to trust zones for full coverage

### 🚀 Demo Scenarios You Can Run

1. **Contractor Access Control:** Instantly segment external users/devices with SGTs and restrict access via SGACLs
2. **PCI DSS Compliance:** Isolate payment systems and enforce audit-ready access policies
3. **IoT Device Isolation:** Quarantine or micro-segment IoT endpoints with dynamic SGT assignment
4. **Incident Response:** Automate 30-second quarantine of compromised users/devices using matrix cell updates
5. **BYOD Segmentation:** Separate personal devices from corporate assets with policy-based controls
6. **Multi-tier App Segmentation:** Enforce least-privilege access between app tiers using TrustSec matrix

**All new tools use token-optimized patterns (`limit`, `fields`, `raw`) for efficient LLM integration.**

See below for legacy features and full API coverage.

![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![FastMCP](https://img.shields.io/badge/FastMCP-2.12.5-green.svg)
![MCP SDK](https://img.shields.io/badge/MCP%20SDK-1.16.0-orange.svg)
![Status](https://img.shields.io/badge/status-production%20ready-brightgreen.svg)

Comprehensive MCP (Model Context Protocol) server for Cisco ISE (Identity Services Engine) integration, providing identity, policy, and endpoint management through AI assistants like Claude.

## ✨ Features

### System & Health Management
- **`get_ise_health()`** - Node health and version information
- **`get_deployment_nodes()`** - List all ISE deployment nodes
- **`get_system_summary()`** - Consolidated system overview with GUI troubleshooting links

### Network Device Management
- **`get_network_devices()`** - List all Network Access Devices (NADs)
- **`get_network_device_by_id()`** - Get detailed device information
- **`add_network_device()`** - Add new network device with RADIUS shared secret
- **`get_network_device_groups()`** - List all device groups
- **`search_devices_by_name()`** - Search devices by name filter

### Endpoint Management
- **`get_endpoints()`** - List all registered endpoints
- **`get_endpoint_by_id()`** - Get detailed endpoint information
- **`get_endpoint_by_mac()`** - Search endpoint by MAC address (auto-normalized)
- **`get_endpoint_groups()`** - List endpoint identity groups
- **`search_endpoints_by_identity_group()`** - Search endpoints by group

### Identity & User Management
- **`get_identity_groups()`** - List all user identity groups
- **`get_internal_users()`** - List internal users

### Policy Management
- **`get_authorization_profiles()`** - List authorization profiles
- **`get_downloadable_acls()`** - List downloadable ACLs (dACLs)

### Guest Services
- **`get_guest_users()`** - List all guest users
- **`get_guest_types()`** - List guest user types

### Profiling & Security
- **`get_profiler_profiles()`** - List profiler profiles
- **`get_sxp_connections()`** - List SXP connections
- **`get_security_groups()`** - List Security Group Tags (SGTs)

### Troubleshooting Tools
- **`get_troubleshooting_guide()`** - Comprehensive guide with GUI navigation links and common issue resolution steps

## 📋 Requirements

- Python 3.10+
- Cisco ISE 1.2+
- Claude Desktop (or other MCP-compatible client)

## 🚀 Quick Installation

```bash
# Clone the repository
git clone https://github.com/vashquez/ISE-MCP.git
cd ISE-MCP

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

**New here?** → Start with [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) for detailed setup!

## ⚙️ Configuration

### 1. Configure ISE Credentials

Edit `config_prod.yaml`:

```yaml
ise_url: "https://your-ise-server.company.com"
username: "your_api_username"
password: "your_api_password"
verify_ssl: false  # Set to true if using valid SSL certificates
```

### 2. Configure Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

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

### 3. Restart Claude Desktop

## 📚 Usage

In Claude Desktop, use natural language:

```
"Show me ISE system summary"
"List all network devices"
"Search for endpoint with MAC AA:BB:CC:DD:EE:FF"
"Get ISE troubleshooting guide"
"Show me all guest users"
"List security groups"
```

## 🔍 API Coverage

This MCP server uses the ISE ERS (External RESTful Services) API, which provides:

✅ **Configuration Management** - Devices, policies, users, groups
✅ **Inventory Queries** - Endpoints, devices, identity groups
✅ **Policy Management** - Authorization profiles, ACLs
✅ **Guest Services** - Guest users and types
✅ **TrustSec** - Security groups and SXP connections

❌ **Not Available via ERS API:**
- Real-time authentication logs (use ISE GUI: Operations > RADIUS > Live Logs)
- Active session monitoring (use ISE GUI: Operations > Authentications)
- System alarms and alerts (use ISE GUI: Operations > Alarms)
- Performance metrics (use ISE GUI: Operations > Dashboard)

💡 **Pro Tip:** Use `get_troubleshooting_guide()` for direct GUI links to these features!

## 📁 Project Structure

```
ISE_MCP/
├── main_prod.py           # Production launcher
├── server_ise.py          # Main MCP server with all tools
├── config_prod.yaml       # Production ISE credentials
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── INSTALLATION_GUIDE.md  # Detailed setup guide
├── QUICKSTART.md          # Quick reference
└── .venv/                 # Virtual environment
```

## 🔐 Security Best Practices

1. **API User Permissions**: Create dedicated ISE admin account with ERS API access
2. **SSL Verification**: Enable `verify_ssl: true` in production with valid certificates
3. **Credential Protection**: Never commit `config_prod.yaml` to version control
4. **Network Security**: Ensure ISE is accessible only from trusted networks

## 🛠️ Troubleshooting

### Issue: Claude doesn't see the MCP server
**Solution**: 
1. Verify config file path in Claude Desktop config
2. Check Python virtual environment path is absolute
3. Restart Claude Desktop completely (Cmd+Q and reopen)

### Issue: API authentication fails
**Solution**:
1. Verify ISE credentials in `config_prod.yaml`
2. Ensure ERS API is enabled in ISE: Administration > System > Settings > API Settings
3. Check API user has admin privileges

### Issue: Tools return empty results
**Solution**:
1. Check if ISE has data (devices, endpoints, etc.)
2. Verify API user has read permissions
3. Check ISE version compatibility (1.2+ required)

### Issue: SSL certificate errors
**Solution**:
1. Set `verify_ssl: false` for self-signed certificates
2. Or install ISE certificate in system trust store

## 📦 Dependencies

- `fastmcp>=2.12.5` - FastMCP framework for MCP protocol
- `mcp>=1.16.0,<1.17.0` - MCP SDK (compatible version)
- `requests` - HTTP client for ISE API calls
- `pyyaml` - YAML configuration file parsing

## 🎯 55+ Available Tools

| Category | Tools | Description |
|----------|-------|-------------|
| **Zero Trust & Access Control (NEW)** | **33** | **Session monitoring, SGT/SGACL/Matrix management, IP-SGT mappings** |
| Session Monitoring | 8 | Active sessions, profiled endpoints, authentication status |
| SGT Management | 8 | Create, update, delete, search Security Group Tags |
| SGACL Management | 6 | Define and manage Security Group ACLs |
| TrustSec Policy Matrix | 7 | Egress matrix cell CRUD and default policies |
| IP-SGT Mappings | 4 | Map non-802.1X devices to trust zones |
| System & Health | 3 | Health, nodes, system summary |
| Network Devices | 5 | List, search, add, get details |
| Endpoints | 5 | List, search by MAC/group, get details |
| Identity & Users | 2 | Identity groups, internal users |
| Policy Management | 2 | Authorization profiles, dACLs |
| Guest Services | 2 | Guest users and types |
| Profiling | 1 | Profiler profiles |
| Security | 2 | SGTs, SXP connections |
| Troubleshooting | 1 | Comprehensive guide with GUI links |

## 🤝 Integration

Works with:
- **Claude Desktop** via MCP protocol
- **ISE ERS API** for configuration management
- **Any MCP-compatible client** (VS Code, Zed, etc.)

## 🎉 Status

✅ Production Ready  
✅ 55+ Tools Implemented (24 Legacy + 33 Zero Trust)  
✅ Zero Trust MVP Ready (v2.0)  
✅ Comprehensive ISE Coverage  
✅ Token-Optimized for LLMs  
✅ Troubleshooting Guide Included

## 📖 Documentation

- **[Installation Guide](INSTALLATION_GUIDE.md)** - Detailed setup instructions
- **[Quick Start](QUICKSTART.md)** - Get running in 5 minutes
- **[ISE ERS API Docs](https://developer.cisco.com/docs/identity-services-engine/)** - Official API reference

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

**Version**: 2.0 (Zero Trust MVP)  
**Last Updated**: October 24, 2025  
**Author**: JW
