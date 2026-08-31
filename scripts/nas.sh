#!/usr/bin/env bash
# NAS(Synology)에서 실행하는 관리 스크립트.
# NAS에 clone한 이 리포지토리 안에서 실행한다 (어느 위치에서 호출해도 됨).
#
# 사용법: ./scripts/nas.sh <명령>
#   update    이미지 재빌드 + 컨테이너 재시작 (git pull을 직접 한 뒤 실행)
#   up        컨테이너 시작 (이미지 없으면 빌드)
#   down      컨테이너 중지 및 제거 (DuckDB 캐시는 볼륨에 유지됨)
#   restart   컨테이너 재시작 (코드 반영 없음, 단순 재기동)
#   status    컨테이너 상태 확인
#   logs      로그 실시간 보기 (Ctrl+C로 종료)
set -euo pipefail
cd "$(dirname "$0")/.."

CONTAINER="opt-portfolio"

# DSM에서는 일반 계정이 docker를 못 쓰는 경우가 많아 sudo 필요 여부를 자동 판별
DOCKER="docker"
if ! docker info >/dev/null 2>&1; then
    DOCKER="sudo docker"
fi

# DSM 7.2(Container Manager)는 `docker compose`, 구버전은 `docker-compose`
if ${DOCKER} compose version >/dev/null 2>&1; then
    COMPOSE="${DOCKER} compose"
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE="${DOCKER/docker/docker-compose}"
else
    echo "오류: docker compose를 찾을 수 없습니다. DSM 패키지 센터에서 Container Manager를 설치하세요." >&2
    exit 1
fi

cmd="${1:-help}"
case "${cmd}" in
    update)
        echo "==> 이미지 재빌드 및 컨테이너 재시작"
        ${COMPOSE} up -d --build
        # 재빌드로 남은 dangling 이미지 정리 (NAS 용량 절약)
        ${DOCKER} image prune -f >/dev/null
        echo "==> 업데이트 완료"
        ${DOCKER} ps --filter "name=${CONTAINER}"
        ;;
    up)
        ${COMPOSE} up -d --build
        echo "시작됨. http://NAS주소:9501"
        ;;
    down)
        ${COMPOSE} down
        ;;
    restart)
        ${COMPOSE} restart
        ;;
    status)
        ${DOCKER} ps -a --filter "name=${CONTAINER}"
        ;;
    logs)
        ${COMPOSE} logs -f --tail=100
        ;;
    help|*)
        grep '^#   ' "$0" | sed 's/^#   //'
        ;;
esac
