#!/bin/bash
# Run ONCE on the Mac Mini to create a permanent public URL for the dashboard.
# Prerequisite: brew install cloudflare/cloudflare/cloudflared
set -e

echo "=== Step 1: Login to Cloudflare (opens browser) ==="
cloudflared tunnel login

echo "=== Step 2: Create tunnel ==="
cloudflared tunnel create hems-twin || true

echo "=== Step 3: Write config ==="
TUNNEL_ID=$(cloudflared tunnel list | grep hems-twin | awk '{print $1}')
mkdir -p ~/.cloudflared
cat > ~/.cloudflared/config.yml << EOF
tunnel: $TUNNEL_ID
credentials-file: /Users/$USER/.cloudflared/$TUNNEL_ID.json
ingress:
  - service: http://localhost:8000
EOF

echo ""
echo "=== Setup complete ==="
echo "Start your server: cd hems-backend && uvicorn main:app --host 0.0.0.0 --port 8000"
echo "Start tunnel:      cloudflared tunnel run hems-twin"
echo "Your public URL:   check 'cloudflared tunnel info hems-twin' for the URL"
