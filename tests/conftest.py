import os

# binance_mcp_server.server.mcp is built at import time from the environment. Expose every
# toolset and write tool so tests can reach all of them; gating is tested with explicit Settings.
os.environ["BINANCE_TOOLSETS"] = "all"
os.environ["BINANCE_ALLOW_TRADING"] = "true"
os.environ["BINANCE_ALLOW_FUNDS"] = "true"
