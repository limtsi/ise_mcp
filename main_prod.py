import os
os.environ["ISE_CONFIG_FILE"] = "config_prod.yaml"
import server_ise

if __name__ == "__main__":
    server_ise.mcp.run()
