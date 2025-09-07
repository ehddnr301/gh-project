"""WireGuard 설정 파일 생성"""
from config.settings import WIREGUARD


def generate_local_config(vm_name: str, vm_public_key: str, 
                         vm_external_ip: str, vm_wg_ip: str,
                         local_private_key: str) -> str:
    """로컬 PC 설정 생성"""
    return f"""[Interface]
Address = {WIREGUARD['local_ip']}
PrivateKey = {local_private_key}
ListenPort = {WIREGUARD['port']}

[Peer]
PublicKey = {vm_public_key}
Endpoint = {vm_external_ip}:{WIREGUARD['port']}
AllowedIPs = {vm_wg_ip}/32
PersistentKeepalive = {WIREGUARD['keepalive']}
"""


def generate_vm_config(vm_wg_ip: str, vm_private_key: str,
                      local_public_key: str, local_external_ip: str) -> str:
    """VM 설정 생성"""
    return f"""[Interface]
Address = {vm_wg_ip}/24
PrivateKey = {vm_private_key}
ListenPort = {WIREGUARD['port']}

[Peer]
PublicKey = {local_public_key}
Endpoint = {local_external_ip}:{WIREGUARD['port']}
AllowedIPs = {WIREGUARD['local_ip'].split('/')[0]}/32
PersistentKeepalive = {WIREGUARD['keepalive']}
"""


def save_local_config(vm_name: str, config: str):
    """기존 wg0.conf에 [Peer] 블록만 추가"""
    import subprocess

    config_file = "/etc/wireguard/wg0.conf"

    # 전달된 config에서 [Peer] 블록만 추출
    if "[Peer]" not in config:
        raise ValueError("[Peer] 블록이 없는 구성입니다.")

    peer_section_start = config.index("[Peer]")
    peer_block = config[peer_section_start:].strip()

    # 앞뒤로 개행을 보장하여 기존 파일과 깔끔히 구분
    content_to_append = "\n" + peer_block + "\n"

    # root 권한으로 안전하게 append
    subprocess.run(
        ['sudo', 'tee', '-a', config_file],
        input=content_to_append.encode(),
        check=True,
    )