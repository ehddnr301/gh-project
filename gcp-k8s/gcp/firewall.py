"""방화벽 설정"""
from .utils import log
from .auth import get_auth_instance
from google.cloud import compute_v1
from config.settings import PROJECT_ID, WIREGUARD
from config.constants import FIREWALL_RULE_NAME


def check_firewall_rule_exists() -> bool:
    """방화벽 규칙 존재 여부 확인 (Compute API 사용)"""
    try:
        auth = get_auth_instance()
        client = compute_v1.FirewallsClient(credentials=auth.get_credentials())
        
        request = compute_v1.GetFirewallRequest(
            project=PROJECT_ID,
            firewall=FIREWALL_RULE_NAME
        )
        
        firewall = client.get(request=request)
        return True
        
    except Exception:
        return False


def create_firewall_rule():
    """WireGuard 방화벽 규칙 생성 (Compute API 사용)"""
    if check_firewall_rule_exists():
        log("방화벽 규칙이 이미 존재합니다")
        return
    
    log("WireGuard 방화벽 규칙 생성 중...")
    
    try:
        auth = get_auth_instance()
        client = compute_v1.FirewallsClient(credentials=auth.get_credentials())
        
        # 방화벽 규칙 설정
        firewall_resource = compute_v1.Firewall(
            name=FIREWALL_RULE_NAME,
            description="Allow WireGuard VPN traffic",
            direction="INGRESS",
            allowed=[
                compute_v1.Allowed(
                    I_p_protocol="udp",
                    ports=[str(WIREGUARD["port"])]
                )
            ],
            source_ranges=["0.0.0.0/0"],
            target_tags=["wireguard-server"]
        )
        
        request = compute_v1.InsertFirewallRequest(
            project=PROJECT_ID,
            firewall_resource=firewall_resource
        )
        
        operation = client.insert(request=request)
        log(f"방화벽 규칙 생성 요청 완료: {operation.name}")
        
        log("✅ 방화벽 규칙 생성 완료")
        
    except Exception as e:
        log(f"방화벽 규칙 생성 실패: {e}", level='ERROR')
        raise