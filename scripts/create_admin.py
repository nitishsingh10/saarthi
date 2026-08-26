#!/usr/bin/env python3
"""
SAARTHI — Create Admin User Script.

Creates the initial admin user for the SAARTHI system.
Must be run once before first login.

Usage:
    python scripts/create_admin.py --username admin --password <password>
    python scripts/create_admin.py  # Uses defaults: admin / saarthi-admin
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from backend.database import init_db, SessionLocal
from backend.auth.service import create_user


def main():
    parser = argparse.ArgumentParser(description="Create a SAARTHI admin user")
    parser.add_argument(
        "--username",
        default="admin",
        help="Admin username (default: admin)",
    )
    parser.add_argument(
        "--password",
        default="saarthi-admin",
        help="Admin password (default: saarthi-admin)",
    )
    parser.add_argument(
        "--role",
        default="ADMIN",
        choices=["ADMIN", "USER"],
        help="User role (default: ADMIN)",
    )

    args = parser.parse_args()

    # Initialize database tables
    init_db()

    # Create user
    db = SessionLocal()
    try:
        user = create_user(db, args.username, args.password, args.role)
        print(f"✓ User created successfully:")
        print(f"  ID:       {user.id}")
        print(f"  Username: {user.username}")
        print(f"  Role:     {user.role}")
        print(f"  Active:   {user.is_active}")
        print()
        print(f"Login with: username='{args.username}' password='{args.password}'")
    except ValueError as e:
        print(f"✗ Error: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
