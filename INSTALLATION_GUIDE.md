# Cisco ISE MCP Installation Guide

## 1. Prerequisites

- macOS or Linux
- Python 3.10 or higher
- Git
- Internet access
- Cisco ISE 1.2+ with ERS API enabled

## 2. Clone the Repository

```bash
git clone https://github.com/vashquez/ISE-MCP.git
cd ISE-MCP
```

## 3. Create Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

## 4. Install Dependencies

```bash
pip install -r requirements.txt
```

Expected packages:
- fastmcp>=2.12.5
- mcp>=1.16.0,<1.17.0
- requests
- PyYAML

## 5. Configure ISE Credentials

### Production Configuration

Edit `config_prod.yaml`:

```yaml
ise_url: "https://your-ise-server.company.com"
username: "your_api_username"
password: "your_api_password"
verify_ssl: false  # Set to true if using valid SSL certificates
```

### Enable ISE ERS API

1. Log into ISE Admin GUI
2. Navigate to: **Administration > System > Settings > API Settings**
3. Enable **ERS (Read/Write)**
4. Create/verify API admin account has proper permissions

## 6. Test ISE MCP Server

```bash
# Activate virtual environment if not already active
source .venv/bin/activate

# Run the MCP server
.venv/bin/python main_prod.py
```

You should see:
```
╭────────────────────────────────────────────────────╮
│               FastMCP  2.0                         │
│                                                    │
│  🖥️  Server name:     Cisco ISE MCP                │
│  📦 Transport:       STDIO                         │
│  🏎️  FastMCP version: 2.12.5                       │
│  🤝 MCP SDK version: 1.16.0                        │
╰────────────────────────────────────────────────────╯

INFO Starting MCP server 'Cisco ISE MCP' with transport 'stdio'
```

## 7. Claude Desktop Integration

### Configure Claude Desktop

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

**Important:** Use absolute paths! Replace `/Applications/MCP/ISE_MCP` with your actual installation path.

### Restart Claude Desktop

1. Completely quit Claude Desktop (Cmd+Q on macOS)
2. Relaunch Claude Desktop
3. The ISE MCP server should connect automatically

### Verify Connection

In Claude Desktop, ask:
```
What MCP servers do you have access to?
```

You should see `ise-mcp-prod` in the list.

## 8. Test MCP Tools

Try these commands in Claude Desktop:

```
Show me ISE system summary
List all network devices
Get ISE troubleshooting guide
```

## 9. Troubleshooting

### Issue: MCP server not starting

**Check Python version:**
```bash
python3 --version  # Should be 3.10 or higher
```

**Check dependencies:**
```bash
source .venv/bin/activate
pip list | grep -E "fastmcp|mcp|requests|PyYAML"
```

**Check for errors:**
```bash
.venv/bin/python main_prod.py 2>&1 | grep -i error
```

### Issue: Authentication fails

**Verify ISE credentials:**
```bash
# Test ISE API manually
curl -k -u "username:password" \
  "https://your-ise-server/ers/config/node/versioninfo" \
  -H "Accept: application/json"
```

**Check ERS API is enabled:**
1. ISE GUI > Administration > System > Settings > API Settings
2. Verify "ERS (Read/Write)" is enabled

### Issue: Claude Desktop doesn't see server

**Verify config file syntax:**
```bash
python3 -m json.tool ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

**Check paths are absolute:**
- Command path should be full path to `.venv/bin/python`
- Args should be full path to `main_prod.py`

**Restart Claude Desktop:**
1. Quit completely (Cmd+Q)
2. Relaunch

### Issue: SSL Certificate Errors

**For self-signed certificates:**
```yaml
verify_ssl: false
```

**For production with valid certificates:**
```yaml
verify_ssl: true
```

### Issue: Empty results from tools

**Check ISE has data:**
- Verify you have configured devices, endpoints, etc.
- Check API user has read permissions
- Try querying ISE GUI first to confirm data exists

## 10. Advanced Configuration

### Multiple Environments

You can run multiple ISE instances:

**Create additional config:**
```bash
cp config_prod.yaml config_lab.yaml
# Edit config_lab.yaml with lab ISE credentials
```

**Create launcher:**
```python
# main_lab.py
import os
os.environ["ISE_CONFIG_FILE"] = "config_lab.yaml"
import server_ise

if __name__ == "__main__":
    server_ise.mcp.run()
```

**Add to Claude Desktop config:**
```json
{
  "mcpServers": {
    "ise-mcp-prod": {
      "command": "/Applications/MCP/ISE_MCP/.venv/bin/python",
      "args": ["/Applications/MCP/ISE_MCP/main_prod.py"]
    },
    "ise-mcp-lab": {
      "command": "/Applications/MCP/ISE_MCP/.venv/bin/python",
      "args": ["/Applications/MCP/ISE_MCP/main_lab.py"]
    }
  }
}
```

## 11. Security Best Practices

1. **Never commit credentials to git:**
   ```bash
   echo "config_prod.yaml" >> .gitignore
   echo "config_lab.yaml" >> .gitignore
   ```

2. **Use dedicated API account:**
   - Create ISE admin account specifically for API access
   - Use strong password
   - Limit permissions to required operations only

3. **Enable SSL verification in production:**
   ```yaml
   verify_ssl: true
   ```

4. **Protect config files:**
   ```bash
   chmod 600 config_prod.yaml
   ```

## 12. Updating

```bash
cd ISE-MCP
git pull
source .venv/bin/activate
pip install -r requirements.txt --upgrade
```

## 13. Uninstallation

```bash
# Remove from Claude Desktop config
# Edit ~/Library/Application Support/Claude/claude_desktop_config.json
# Remove the ise-mcp-prod entry

# Remove files
cd /Applications/MCP
rm -rf ISE_MCP
```

## 14. Getting Help

- Check [README.md](README.md) for features and usage
- Check [QUICKSTART.md](QUICKSTART.md) for quick reference
- Review ISE ERS API documentation: https://developer.cisco.com/docs/identity-services-engine/
- Create issue on GitHub: https://github.com/vashquez/ISE-MCP/issues

---

**Installation complete!** You should now have a fully functional ISE MCP server connected to Claude Desktop.
