#!/usr/bin/env python3
"""
SAARTHI — Server Launch Script.

Starts the SAARTHI server bound to the LAN interface.
Automatically discovers and prints the LAN IP address
so other laptops on the network can connect.

Usage:
    python scripts/run_server.py
    python scripts/run_server.py --host 0.0.0.0 --port 8000
"""

import argparse
import socket
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def get_lan_ip() -> str:
    """Discover the machine's LAN IP address."""
    try:
        # Create a UDP socket to determine the default route IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0)
        # Doesn't actually send data — just determines the route
        s.connect(("10.254.254.254", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    parser = argparse.ArgumentParser(description="Start the SAARTHI server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")

    args = parser.parse_args()

    lan_ip = get_lan_ip()

    print("=" * 60)
    print("  SAARTHI — Sovereign Agentic AI Workbench")
    print("=" * 60)
    print()
    print(f"  Server binding to:  {args.host}:{args.port}")
    print(f"  LAN IP detected:    {lan_ip}")
    print()
    print("  ┌─────────────────────────────────────────┐")
    print(f"  │  Local:   http://localhost:{args.port}         │")
    print(f"  │  LAN:     http://{lan_ip}:{args.port}  │")
    print("  │  API Docs: /api/docs                    │")
    print("  └─────────────────────────────────────────┘")
    print()
    print("  Other laptops on the same network can access SAARTHI at:")
    print(f"    http://{lan_ip}:{args.port}")
    print()
    print("  Press Ctrl+C to stop the server.")
    print("=" * 60)
    print()

    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
