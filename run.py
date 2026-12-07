#!/usr/bin/env python3
"""
GIGASEEK OSINT Framework — Launcher
Creator: Anonymous-beta
"""

import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    print("""
    ▄██████▄  ▄█     █▄  ▄██████▄   ▄████████ ▄██   ▄   ███    █▄   ▄█   ▄███████▄ 
   ███    ███ ███     ███ ███    ███ ███    ███ ███   ██▄ ███    ███ ███  ██▀     ▄██ 
   ███    █▀  ███     ███ ███    ███ ███    █▀  ███▄▄▄███ ███    ███ ███▌ ██▄   ▄██▀  
  ▄███▄▄▄    ███     ███ ███    ███ ███        ▀▀▀▀▀▀███ ███    ███ ███▌  ▀█████▀    
 ▀▀███▀▀▀    ███     ███ ███    ███ ███        ▄██   ███ ███    ███ ███  ▄██▀▀▀██▄   
   ███    █▄ ███     ███ ███    ███ ███    █▄  ███   ███ ███    ███ ███  ██▄   ▄███  
   ███    ███ ███ ▄█▌ ███ ███    ███ ███    ███ ███   ███ ███    ███ ███   ▀██████▀▀  
   ████████▀   ▀███▀   ▀▀  ▀██████▀   ████████▀   ▀█████▀  ████████▀  █▀             
    """)
    print("  ⛧ GIGASEEK OSINT FRAMEWORK ⛧")
    print("  Creator: Anonymous-beta")
    print("  Version: 1.0.0")
    print()
    
    # Check if running in TUI mode
    if len(sys.argv) > 1 and sys.argv[1] == "tui":
        from gigaseek.tui import run_tui
        run_tui()
    elif len(sys.argv) > 1 and sys.argv[1] == "web":
        from web.app import run_web
        run_web()
    else:
        # Default to CLI
        from gigaseek.cli import cli
        cli()


if __name__ == "__main__":
    main()
