#!/usr/bin/env python3
"""
GCP WireGuard 자동 설정 스크립트
"""
import sys
import argparse
from gcp.utils import log, check_project_exists
from gcp.api_manager import enable_apis
from gcp.firewall import create_firewall_rule
from gcp.compute import (
    create_instance_template,
    create_mig,
    resize_mig,
    list_mig_instance_names,
    run_k8s_join,
    generate_k8s_join_command,
    label_nodes_worker,
)
from wireguard.setup import setup_wireguard
from config.settings import PROJECT_ID


def main():
    """메인 실행 함수"""
    parser = argparse.ArgumentParser(description='GCP WireGuard 자동 설정')
    parser.add_argument('--dry-run', action='store_true', help='실행 미리보기')
    parser.add_argument('--step', type=int, help='특정 단계부터 시작 (1-6)')
    parser.add_argument('--size', type=int, default=1, help='VM 개수')
    parser.add_argument('--scale', type=int, help='MIG 크기 조정 (인스턴스 수)')
    parser.add_argument('--k8s-join', action='store_true', help='로컬에서 join 명령 생성 후 MIG 전체에 실행')
    args = parser.parse_args()

    # 단독 스케일 명령 처리
    if args.scale is not None:
        if args.dry_run:
            log("=== 실행 계획 ===")
            if args.scale <= 0:
                log(f"[scale] 프로젝트 확인 -> MIG 크기 {args.scale}로 조정 -> (옵션) 로컬 join/노드 라벨링 생략 -> WireGuard 설정 생략")
            else:
                log(f"[scale] 프로젝트 확인 -> MIG 크기 {args.scale}로 조정 -> (옵션) 로컬 join 생성 후 신규 노드에 실행 -> 신규 노드 worker 라벨 적용 -> WireGuard 설정")
            return

        log("=== MIG 스케일 조정 시작 ===")
        if not check_project_exists(PROJECT_ID):
            log(f"❌ 프로젝트 '{PROJECT_ID}'를 찾을 수 없습니다")
            sys.exit(1)
        try:
            # 스케일 전 인스턴스 목록
            before = set(list_mig_instance_names())

            resize_mig(args.scale)

            # 스케일 후 인스턴스 목록 및 신규 대상
            after = set(list_mig_instance_names())
            new_nodes = sorted(list(after - before))
            # scale 이 0인 경우 WireGuard 설정은 생략
            if args.scale and args.scale > 0:
                # Kubernetes 설정 전에 WireGuard 설정을 선행
                setup_wireguard()
                # 신규 노드가 있으면 조인 및 라벨 적용 수행
                if new_nodes:
                    try:
                        join_cmd = generate_k8s_join_command()
                        log(f"신규 노드에 kubeadm join 실행: {new_nodes}")
                        run_k8s_join(join_cmd, target_names=new_nodes)
                        label_nodes_worker(target_names=new_nodes)
                    except Exception as e:
                        log(f"경고: join 자동 실행 실패, 수동 수행 필요: {e}", level='ERROR')
            else:
                log("scale=0: WireGuard 설정을 생략합니다")
        except Exception as e:
            log(f"❌ 스케일 조정 실패: {e}", level='ERROR')
            sys.exit(1)
        if args.scale and args.scale > 0:
            log("=== 스케일 조정 및 WireGuard 설정 완료 ===")
            log("연결 확인: sudo wg show")
        else:
            log("=== 스케일 조정 완료 (WireGuard 설정 생략) ===")
        return

    # 단독 조인 명령 실행 처리: 매번 로컬에서 join 생성
    if args.k8s_join:
        if args.dry_run:
            log("=== 실행 계획 ===")
            log("[k8s-join] WireGuard 설정 -> 로컬에서 join 생성 -> MIG 인스턴스 조회 -> 각 인스턴스에서 조인 명령 실행 -> 노드 worker 라벨 적용")
            return
        log("=== Kubernetes 조인 명령 실행 시작 ===")
        try:
            # Kubernetes 조인 전에 WireGuard 설정을 선행
            setup_wireguard()
            join_cmd = generate_k8s_join_command()
            run_k8s_join(join_cmd)
            # MIG 전체에 worker 라벨 적용 (조인 대상이 MIG 전체이므로 동일하게 적용)
            label_nodes_worker()
        except Exception as e:
            log(f"❌ 조인 명령 실행 실패: {e}", level='ERROR')
            sys.exit(1)
        log("=== 조인 명령 실행 완료 ===")
        return

    # 실행 단계 정의
    steps = [
        ("Service Account 인증 확인", lambda: check_project_exists(PROJECT_ID)),
        ("API 활성화", enable_apis),
        ("방화벽 설정", create_firewall_rule),
        ("인스턴스 템플릿 생성", create_instance_template),
        ("MIG 생성", lambda: create_mig(args.size)),
        ("WireGuard 설정", setup_wireguard)
    ]

    if args.dry_run:
        log("=== 실행 계획 ===")
        for i, (desc, _) in enumerate(steps, 1):
            if not args.step or i >= args.step:
                log(f"[{i}/6] {desc}")
        return

    log("=== GCP WireGuard 설정 시작 ===")
    
    start_step = args.step or 1
    for i, (desc, func) in enumerate(steps, 1):
        if i < start_step:
            continue
            
        log(f"[{i}/6] {desc}...")
        try:
            result = func()
            if i == 1 and not result:  # 프로젝트 체크
                log(f"❌ 프로젝트 '{PROJECT_ID}'를 찾을 수 없습니다")
                sys.exit(1)
        except Exception as e:
            log(f"❌ 단계 {i} 실패: {e}", level='ERROR')
            sys.exit(1)
    
    log("=== 설정 완료 ===")
    log("연결 확인: sudo wg show")


if __name__ == '__main__':
    main()