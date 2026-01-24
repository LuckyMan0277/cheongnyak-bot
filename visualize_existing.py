#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
기존 공고 데이터 시각화 스크립트

역할:
- data/ 폴더의 기존 CSV 파일들을 네이버 지도 시각화 HTML로 변환
- 새 크롤링 없이 기존 데이터만 시각화할 때 사용
"""

import argparse
import sys
from pathlib import Path

from modules.map_visualizer import MapVisualizer


def visualize_all(data_dir: Path, visualizer: MapVisualizer):
    """모든 공고 폴더의 CSV 시각화"""
    csv_files = list(data_dir.glob('*/도로명주소.csv'))

    if not csv_files:
        print(f"[오류] {data_dir}에 도로명주소.csv 파일이 없습니다.")
        return

    print(f"발견된 CSV 파일: {len(csv_files)}개")
    print("-" * 50)

    success = 0
    for csv_path in csv_files:
        notice_name = csv_path.parent.name
        print(f"\n[처리] {notice_name}")

        html_path = visualizer.visualize_from_csv(csv_path)
        if html_path:
            success += 1

    print()
    print("=" * 50)
    print(f"완료: {success}/{len(csv_files)}개 시각화 생성")
    print("=" * 50)


def visualize_single(csv_path: Path, visualizer: MapVisualizer):
    """단일 CSV 파일 시각화"""
    if not csv_path.exists():
        print(f"[오류] 파일을 찾을 수 없습니다: {csv_path}")
        return

    html_path = visualizer.visualize_from_csv(csv_path)
    if html_path:
        print()
        print("=" * 50)
        print(f"시각화 생성 완료: {html_path}")
        print("브라우저에서 열어 지도를 확인하세요.")
        print("=" * 50)


def list_available():
    """사용 가능한 CSV 파일 목록 출력"""
    project_root = Path(__file__).parent
    data_dir = project_root / 'data' / 'sh'

    if not data_dir.exists():
        print("[오류] data/sh 폴더가 없습니다. 먼저 main.py를 실행하세요.")
        return

    csv_files = list(data_dir.glob('*/도로명주소.csv'))

    if not csv_files:
        print("[오류] data/sh 폴더에 도로명주소.csv 파일이 없습니다.")
        return

    print("=" * 60)
    print("사용 가능한 공고 데이터")
    print("=" * 60)

    for idx, csv_path in enumerate(csv_files, 1):
        notice_name = csv_path.parent.name

        # CSV에서 주소 수 확인
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
            addr_count = max(0, len(lines) - 1)  # 헤더 제외

        # HTML 존재 여부 확인
        html_exists = (csv_path.parent / '지도_시각화.html').exists()
        status = "✓ 시각화됨" if html_exists else "○ 미시각화"

        print(f"{idx}. {status} | {notice_name}")
        print(f"   주소: {addr_count}개 | {csv_path}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description='기존 공고 데이터 시각화',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시:
  python visualize_existing.py --all           # 모든 공고 시각화
  python visualize_existing.py --list          # 사용 가능한 공고 목록
  python visualize_existing.py --file data/sh/[SH]공고명/도로명주소.csv
        """
    )

    parser.add_argument('--all', action='store_true', help='모든 기존 공고 시각화')
    parser.add_argument('--list', action='store_true', help='사용 가능한 공고 목록 표시')
    parser.add_argument('--file', type=str, help='특정 CSV 파일 시각화')

    args = parser.parse_args()

    if args.list:
        list_available()
        return

    visualizer = MapVisualizer()

    # API 키 확인
    if not visualizer.kakao_api_key:
        print("[경고] KAKAO_REST_API_KEY가 설정되지 않았습니다.")
        print("       .env 파일에 카카오 API 키를 설정하세요.")
        print("       (지오코딩 불가로 시각화가 제한됩니다)")
        print()

    if not visualizer.naver_client_id:
        print("[경고] NAVER_MAP_CLIENT_ID가 설정되지 않았습니다.")
        print("       .env 파일에 네이버 지도 API Client ID를 설정하세요.")
        print("       발급: https://console.ncloud.com → Maps → Web Dynamic Map")
        print()

    if args.file:
        visualize_single(Path(args.file), visualizer)
    elif args.all:
        project_root = Path(__file__).parent
        data_dir = project_root / 'data' / 'sh'
        visualize_all(data_dir, visualizer)
    else:
        # 기본: 목록 표시
        list_available()
        print()
        print("시각화하려면 --all 또는 --file 옵션을 사용하세요.")


if __name__ == '__main__':
    main()
