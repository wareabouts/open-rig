#!/bin/zsh
cd "${0:A:h}"
exec .venv/bin/python usb_bridge_server.py
