"""
Binance MCP Server: builds the MCP server from the tool registry.

Which tools a client sees is decided here, from Settings:

- ``BINANCE_TOOLSETS`` picks the product areas (spot, futures, margin, ...).
- ``BINANCE_ALLOW_TRADING`` / ``BINANCE_ALLOW_FUNDS`` unlock tools whose risk is
  config/trade or funds. Read-only tools are always on.

Tools themselves live in ``binance_mcp_server.toolsets`` (typed) and
``binance_mcp_server.core.generic`` (every other catalogued endpoint).
"""

import sys
import logging
import argparse
from importlib.metadata import PackageNotFoundError, version
from typing import Optional

from mcp.server import MCPServer

from binance_mcp_server.core.config import Settings, get_settings
from binance_mcp_server.core.registry import build_tools
from binance_mcp_server.security import SecurityConfig, validate_api_credentials, security_audit_log


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)


logger = logging.getLogger(__name__)


try:
    __version__ = version("binance-mcp-server")
except PackageNotFoundError:
    __version__ = "0.0.0"


def instructions(settings: Settings) -> str:
    writes = []
    if settings.allow_trading:
        writes.append("orders and account settings")
    if settings.allow_funds:
        writes.append("fund movements (withdrawals, transfers, borrowing, earn)")
    return f"""
    Access to a Binance account{' on TESTNET' if settings.testnet else ''}. Enabled toolsets: {', '.join(sorted(settings.toolsets))}.

    - Tools are named <toolset>_<action>, e.g. spot_get_ticker_price, futures_get_pnl.
    - Typed tools cover the common actions. Every other endpoint of an enabled toolset is
      available through <toolset>_query (read-only) and <toolset>_execute (changes the account);
      call describe_endpoint to see an endpoint's parameters before using it.
    - Write access: {', '.join(writes) if writes else 'none (read-only server)'}.
      Write tools act on the real account unless on testnet. Confirm with the user before calling one.

    Results are structured. When a tool fails with an error you can act on (invalid
    input, or Binance rejecting the request with a code and message), adjust the
    arguments and try again.
    """


def create_server(settings: Optional[Settings] = None) -> MCPServer:
    settings = settings or get_settings()
    tools = build_tools(settings)
    logger.info(f"Registered {len(tools)} tools (toolsets: {', '.join(sorted(settings.toolsets))}; "
                f"trading: {settings.allow_trading}; funds: {settings.allow_funds})")
    return MCPServer(name="binance-mcp-server", version=__version__, instructions=instructions(settings), tools=tools)


mcp = create_server()


def validate_configuration() -> bool:
    """
    Validate server configuration and dependencies with security checks.

    Returns:
        bool: True if configuration is valid and secure, False otherwise
    """
    try:
        # Validate basic configuration
        config = get_settings()
        if config.errors():
            logger.error("Invalid Binance configuration:")
            for error in config.errors():
                logger.error(f"  • {error}")
            return False

        # Validate API credentials security
        if not validate_api_credentials():
            logger.error("API credentials validation failed")
            return False

        # Validate security configuration
        security_config = SecurityConfig()
        if not security_config.is_secure():
            logger.warning("Security configuration warnings:")
            for warning in security_config.get_security_warnings():
                logger.warning(f"  • {warning}")
            # Don't fail on security warnings, just log them

        # Log successful validation with security audit
        security_audit_log(
            "configuration_validated",
            {
                "testnet": config.testnet,
                "security_enabled": security_config.is_secure()
            }
        )

        logger.info(f"Configuration validated successfully (testnet: {config.testnet})")
        logger.info(f"Security features enabled: {security_config.is_secure()}")
        return True

    except ImportError as e:
        logger.error(f"Failed to import configuration module: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Configuration validation failed: {str(e)}")
        security_audit_log(
            "configuration_validation_failed",
            {"error": str(e)},
            level="ERROR"
        )
        return False


def main() -> None:
    """
    Main entry point for the Binance MCP Server.

    Handles argument parsing, configuration validation, and server startup
    with proper error handling and exit codes.

    Exit Codes:
        0: Successful execution or user interruption
        1: Configuration error or validation failure
        84: Server startup or runtime error
    """
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Binance MCP Server - Model Context Protocol server for Binance API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
        Examples:
            %(prog)s                           # Start with STDIO transport (default)
            %(prog)s --transport streamable-http          # Start with streamable-http transport for testing
            %(prog)s --transport sse --port 8080 --host 0.0.0.0  # Custom SSE configuration
        """
    )

    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="Transport method to use (stdio for MCP clients, streamable-http/sse for testing)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for HTTP transport (default: 8000)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="localhost",
        help="Host for HTTP transport (default: localhost)"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Set logging level (default: INFO)"
    )

    args = parser.parse_args()

    # Configure logging level based on argument
    logging.getLogger().setLevel(getattr(logging, args.log_level))


    logger.info(f"Starting Binance MCP Server with {args.transport} transport")
    logger.info(f"Log level set to: {args.log_level}")


    # Validate configuration before starting server
    if not validate_configuration():
        logger.error("Configuration validation failed. Please check your environment variables.")
        logger.error("Required: BINANCE_API_KEY, BINANCE_API_SECRET")
        logger.error("Optional: BINANCE_TESTNET, BINANCE_TOOLSETS, BINANCE_ALLOW_TRADING, BINANCE_ALLOW_FUNDS")
        sys.exit(84)


    if args.transport in ["streamable-http", "sse"]:
        logger.info(f"HTTP server will start on {args.host}:{args.port}")
        logger.info("HTTP mode is primarily for testing. Use STDIO for MCP clients.")
    else:
        logger.info("STDIO mode: Ready for MCP client connections")


    try:
        if args.transport == "stdio":
            logger.info("Initializing STDIO transport...")
            create_server().run(transport="stdio")
        else:
            logger.info(f"Initializing {args.transport} transport on {args.host}:{args.port}")
            create_server().run(transport=args.transport, port=args.port, host=args.host)

    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user (Ctrl+C)")
        sys.exit(0)

    except ImportError as e:
        logger.error(f"Missing required dependencies: {str(e)}")
        logger.error("Please ensure all required packages are installed")
        sys.exit(84)

    except OSError as e:
        if "Address already in use" in str(e):
            logger.error(f"Port {args.port} is already in use. Please choose a different port.")
            sys.exit(84)
        else:
            logger.error(f"Network error during server startup: {str(e)}")
            sys.exit(84)

    except Exception as e:
        logger.error(f"Server startup failed with unexpected error: {str(e)}")
        logger.error("This is likely a configuration or environment issue")
        sys.exit(84)


if __name__ == "__main__":
    main()
