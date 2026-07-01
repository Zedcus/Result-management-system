#!/usr/bin/env bash
# Run a local SMTP debug server for OTP and notification testing.
# It prints all incoming emails to the terminal.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"${SCRIPT_DIR}/venv/bin/python3" -m aiosmtpd -n -l localhost:1025
