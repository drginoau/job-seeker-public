#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
python3 Server/AdminConsole.py
echo ""
read -n 1 -s -r -p "按任意键关闭窗口..."
echo ""
