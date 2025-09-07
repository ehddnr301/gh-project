"""GCP API 관리"""
from typing import Dict
from .utils import log
from .auth import get_auth_instance
from googleapiclient import discovery
from config.settings import PROJECT_ID, REQUIRED_APIS


def check_apis_enabled() -> Dict[str, bool]:
    """API 활성화 상태 체크 (Service Usage API 사용)"""
    log("API 활성화 상태 확인 중...")
    
    try:
        auth = get_auth_instance()
        service = discovery.build('serviceusage', 'v1', credentials=auth.get_credentials())
        
        # 프로젝트의 서비스 상태 확인
        parent = f"projects/{PROJECT_ID}"
        
        status = {}
        for api in REQUIRED_APIS:
            try:
                service_name = f"{parent}/services/{api}"
                request = service.services().get(name=service_name)
                response = request.execute()
                
                is_enabled = response.get('state') == 'ENABLED'
                status[api] = is_enabled
                log(f"  {api}: {'✅' if is_enabled else '❌'}")
                
            except Exception as e:
                log(f"  {api}: ❌ (확인 실패: {str(e)[:50]}...)")
                status[api] = False
        
        return status
        
    except Exception as e:
        log(f"API 상태 확인 실패: {e}", level='ERROR')
        # 확인 실패시 단순히 로그만 출력하고 비활성화로 가정
        log("API 상태 확인이 불가능합니다. 수동으로 확인해주세요.")
        return {api: False for api in REQUIRED_APIS}


def enable_apis():
    """필요한 API들 활성화 상태 확인 및 안내"""
    log("=== API 활성화 상태 확인 ===")
    
    status = check_apis_enabled()
    disabled_apis = [api for api, enabled in status.items() if not enabled]
    
    if not disabled_apis:
        log("✅ 모든 필요한 API가 활성화되어 있습니다!")
        return
    
    log(f"❌ 다음 {len(disabled_apis)}개 API가 비활성화되어 있습니다:")
    for api in disabled_apis:
        log(f"  - {api}")
    
    log("")
    log("📝 API 활성화 방법:")
    log("1. GCP Console → APIs & Services → Library로 이동")
    log(f"2. 프로젝트 '{PROJECT_ID}' 선택 확인")
    log("3. 아래 링크들을 클릭하여 각 API를 활성화:")
    log("")
    
    console_urls = {
        'compute.googleapis.com': f'https://console.developers.google.com/apis/api/compute.googleapis.com/overview?project={PROJECT_ID}',
        'servicemanagement.googleapis.com': f'https://console.developers.google.com/apis/api/servicemanagement.googleapis.com/overview?project={PROJECT_ID}',
        'servicecontrol.googleapis.com': f'https://console.developers.google.com/apis/api/servicecontrol.googleapis.com/overview?project={PROJECT_ID}',
        'cloudresourcemanager.googleapis.com': f'https://console.developers.google.com/apis/api/cloudresourcemanager.googleapis.com/overview?project={PROJECT_ID}',
        'serviceusage.googleapis.com': f'https://console.developers.google.com/apis/api/serviceusage.googleapis.com/overview?project={PROJECT_ID}'
    }
    
    for api in disabled_apis:
        if api in console_urls:
            log(f"  • {api}")
            log(f"    {console_urls[api]}")
            log("")
    
    log("⚠️ 중요: Service Account로는 API를 직접 활성화할 수 없습니다.")
    log("GCP Console에서 수동으로 활성화해주세요.")
    
    # 사용자 입력 대기
    try:
        log("")
        input("모든 필요한 API를 활성화했으면 Enter를 눌러주세요...")
        log("✅ 계속 진행합니다...")
    except KeyboardInterrupt:
        log("작업이 취소되었습니다.", level='ERROR')
        raise