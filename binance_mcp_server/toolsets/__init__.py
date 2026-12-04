"""Typed tools, one package per toolset (see core.config.TOOLSETS).

Importing this package registers every typed tool with core.registry. Endpoints of a
toolset without a typed tool are still served by the generic tools in core.generic.
"""

from binance_mcp_server.toolsets import futures, spot, wallet  # noqa: F401
