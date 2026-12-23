#!/bin/bash
# aws-login.sh - logs you in to AWS so Vivi's research and chat work.
# The "Vivi - AWS login" desktop icon runs this file.
export PATH="$HOME/.local/bin:$PATH"
echo "================================================"
echo "  Vivi - AWS login"
echo "================================================"
echo "  A link or browser page appears below."
echo "  Open it, sign in to AWS and approve."
echo
aws login
echo
if aws sts get-caller-identity >/dev/null 2>&1; then
  echo "  Done: you are logged in."
  echo "  Research and chat in Vivi work now. No restart needed."
else
  echo "  Not logged in yet. Close this window and try the icon again."
fi
echo
read -r -p "  Press Enter to close this window..." _