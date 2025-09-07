"""상수 정의"""

# 리소스 이름
INSTANCE_TEMPLATE_NAME = 'wireguard-template'
MIG_NAME = 'wireguard-mig'
FIREWALL_RULE_NAME = 'allow-wireguard'

# WireGuard 설치 스크립트
STARTUP_SCRIPT = r'''#!/bin/bash
set -e

# 로그 파일 설정
exec > >(tee -a /var/log/startup-script.log) 2>&1
echo "$(date): Starting WireGuard setup..."

# 패키지 업데이트 및 WireGuard 설치
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y wireguard wireguard-tools

# WireGuard 디렉토리 생성
mkdir -p /etc/wireguard
chmod 700 /etc/wireguard

# WireGuard 키 생성
cd /etc/wireguard
wg genkey | tee private.key | wg pubkey > public.key
chmod 600 private.key
chmod 644 public.key

# IP forwarding 활성화
echo 'net.ipv4.ip_forward = 1' >> /etc/sysctl.conf
sysctl -p

# WireGuard 서비스 활성화
systemctl enable systemd-networkd
systemctl enable wg-quick@wg0

echo "$(date): WireGuard setup completed"

echo "$(date): Starting Kubernetes prerequisites setup..."

# 1) 스왑 비활성화
swapoff -a || true
sed -i '/ swap / s/^\(.*\)$/#\1/g' /etc/fstab || true

# 2) 필수 커널 모듈 로드 및 지속화
cat <<EOF >/etc/modules-load.d/k8s.conf
overlay
br_netfilter
vxlan
EOF
modprobe overlay || true
modprobe br_netfilter || true
modprobe vxlan || true

# 3) 시스템 네트워크 커널 파라미터 설정
cat <<EOF >/etc/sysctl.d/k8s.conf
net.bridge.bridge-nf-call-ip6tables = 1
net.bridge.bridge-nf-call-iptables = 1
net.ipv4.ip_forward = 1
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0
EOF
sysctl --system

# 4) containerd 런타임 설치 및 설정
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y ca-certificates curl gnupg lsb-release
mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" > /etc/apt/sources.list.d/docker.list
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y containerd.io
mkdir -p /etc/containerd
containerd config default > /etc/containerd/config.toml
sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
systemctl restart containerd
systemctl enable containerd

# 5) Kubernetes 저장소 추가 및 kubeadm, kubelet, kubectl 설치
curl -fsSL https://pkgs.k8s.io/core:/stable:/v1.30/deb/Release.key | gpg --dearmor -o /etc/apt/keyrings/kubernetes.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes.gpg] https://pkgs.k8s.io/core:/stable:/v1.30/deb/ /" > /etc/apt/sources.list.d/kubernetes.list
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl

echo "$(date): WireGuard setup completed"
'''