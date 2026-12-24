#!/usr/bin/env bash
set -euo pipefail

HOST_NAME="${HOST_NAME:-$(hostname)}"
SERVICE_NAME="${SERVICE_NAME:-nginx}"
FAULT_FILE="/var/lib/sshmon-faults/${HOST_NAME}.json"
PUBKEY_SRC="/run/ssh-pubkey/id_ed25519.pub"
PUBKEY_DST="/etc/ssh/authorized_keys_n8nmon"

# Persist host identity vars for SSH probe sessions
cat >/etc/profile.d/sshmon_env.sh <<EOF
export HOST_NAME="${HOST_NAME}"
export SERVICE_NAME="${SERVICE_NAME}"
EOF
cat >/etc/sshmon-host.env <<EOF
HOST_NAME=${HOST_NAME}
SERVICE_NAME=${SERVICE_NAME}
EOF
chmod 0644 /etc/sshmon-host.env

# Generate host keys if missing
if [ ! -f /etc/ssh/ssh_host_ed25519_key ]; then
  ssh-keygen -t ed25519 -f /etc/ssh/ssh_host_ed25519_key -N "" >/dev/null
fi
if [ ! -f /etc/ssh/ssh_host_rsa_key ]; then
  ssh-keygen -t rsa -b 3072 -f /etc/ssh/ssh_host_rsa_key -N "" >/dev/null
fi

# Install public key owned by root:root 0644 (StrictModes-safe on Linux & Windows Docker Desktop)
install_pubkey() {
  if [ -f "${PUBKEY_SRC}" ]; then
    cp "${PUBKEY_SRC}" "${PUBKEY_DST}"
    chown root:root "${PUBKEY_DST}"
    chmod 0644 "${PUBKEY_DST}"
  fi
}
install_pubkey

# Lightweight background worker representing the monitored service
(
  exec -a "${SERVICE_NAME}" bash -c 'while true; do sleep 60; done'
) &

SSHD_PID=""
start_sshd() {
  if [ -n "${SSHD_PID}" ] && kill -0 "${SSHD_PID}" 2>/dev/null; then
    return
  fi
  install_pubkey
  /usr/sbin/sshd -D -e &
  SSHD_PID=$!
}

stop_sshd() {
  if [ -n "${SSHD_PID}" ] && kill -0 "${SSHD_PID}" 2>/dev/null; then
    kill "${SSHD_PID}" 2>/dev/null || true
    wait "${SSHD_PID}" 2>/dev/null || true
  fi
  SSHD_PID=""
}

trap 'stop_sshd; exit 0' SIGTERM SIGINT

# Supervisor loop: supports real TCP/SSH refusal fault injection without Docker socket exposure
while true; do
  UNREACHABLE="false"
  if [ -f "${FAULT_FILE}" ]; then
    UNREACHABLE=$(jq -r '.ssh_unreachable // false' "${FAULT_FILE}" 2>/dev/null || echo "false")
  fi

  if [ "${UNREACHABLE}" = "true" ]; then
    stop_sshd
  else
    start_sshd
  fi
  sleep 0.5
done
