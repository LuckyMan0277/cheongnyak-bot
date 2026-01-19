#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
주소 정규화 모듈

역할:
- 지번/도로명 주소를 도로명 주소로 통일
- 중복 제거
- CSV 파일로 저장
"""

import os
import re
import csv
import time
import requests
from pathlib import Path
from typing import List, Set, Optional
from dotenv import load_dotenv

# 프로젝트 루트의 .env 파일 로드
project_root = Path(__file__).parent.parent
load_dotenv(project_root / '.env')


class AddressNormalizer:
    """주소 정규화 및 중복 제거"""

    def __init__(self):
        self.juso_api_key = os.getenv('JUSO_API_KEY')
        self.kakao_api_key = os.getenv('KAKAO_REST_API_KEY')
        self.invalid_addresses = []  # 검증 실패한 주소 목록

    def normalize_to_road(self,
                          jibun_addresses: List[str],
                          road_addresses: List[str],
                          full_addresses: List[str] = None,
                          validate: bool = True) -> List[str]:
        """
        모든 주소를 도로명 주소로 통일하고 중복 제거

        Args:
            jibun_addresses: 지번 주소 리스트
            road_addresses: 도로명 주소 리스트
            full_addresses: 전체 주소 리스트 (선택)
            validate: 주소 검증 여부 (기본 True)

        Returns:
            중복 제거된 도로명 주소 리스트
        """
        all_road_addresses = set()
        self.invalid_addresses = []  # 초기화

        # 1. 이미 도로명인 주소 추가 (검증 포함)
        for addr in road_addresses:
            normalized = self._normalize_road_address(addr)
            if normalized:
                if validate:
                    if self._validate_address(normalized):
                        all_road_addresses.add(normalized)
                    else:
                        self.invalid_addresses.append(normalized)
                else:
                    all_road_addresses.add(normalized)

        # 2. 전체 주소에서 도로명 추출
        if full_addresses:
            for addr in full_addresses:
                road = self._extract_road_from_full(addr)
                if road:
                    if validate:
                        if self._validate_address(road):
                            all_road_addresses.add(road)
                        else:
                            self.invalid_addresses.append(road)
                    else:
                        all_road_addresses.add(road)
                else:
                    # 도로명이 아니면 지번으로 간주하고 변환 시도
                    jibun = self._extract_jibun_from_full(addr)
                    if jibun:
                        converted = self._jibun_to_road(f"서울특별시 {jibun}")
                        if converted:
                            all_road_addresses.add(converted)

        # 3. 지번 주소를 도로명으로 변환
        if jibun_addresses:
            print(f"  [AddressNormalizer] {len(jibun_addresses)}개 지번 주소 변환 중...")
            for jibun in jibun_addresses:
                # 서울 주소로 확장
                full_jibun = f"서울특별시 {jibun}" if not jibun.startswith('서울') else jibun
                road = self._jibun_to_road(full_jibun)
                if road:
                    all_road_addresses.add(road)
                time.sleep(0.1)  # API 호출 제한

        if self.invalid_addresses:
            print(f"  [AddressNormalizer] 검증 실패 주소: {len(self.invalid_addresses)}개")
            for inv in self.invalid_addresses:
                print(f"    - {inv}")

        print(f"  [AddressNormalizer] 최종 도로명 주소: {len(all_road_addresses)}개")
        return sorted(all_road_addresses)

    def save_to_csv(self, addresses: List[str], save_path: Path) -> Path:
        """
        주소 목록을 CSV로 저장

        Args:
            addresses: 주소 리스트
            save_path: 저장 경로

        Returns:
            저장된 파일 경로
        """
        with open(save_path, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['도로명주소'])
            for addr in addresses:
                writer.writerow([addr])

        return save_path

    def _normalize_road_address(self, addr: str) -> Optional[str]:
        """도로명 주소 정규화"""
        if not addr:
            return None

        # 공백 정규화
        normalized = re.sub(r'\s+', ' ', addr).strip()

        # "서울특별시" 제거
        normalized = normalized.replace('서울특별시 ', '').replace('서울 ', '')

        return normalized if normalized else None

    def _validate_address(self, addr: str) -> bool:
        """
        주소가 실제 건물 주소인지 검증

        - 도로명만 있고 건물번호가 없는 경우 제외
        - API로 검색되지 않는 주소 제외
        - 건물명이 없는 도로 주소 제외

        Returns:
            True: 유효한 건물 주소
            False: 도로명만 있거나 유효하지 않은 주소
        """
        if not addr:
            return False

        # 1. 먼저 패턴으로 건물번호 형식인지 확인
        # 유효한 주소: "신내로16길 33", "강남대로 123"
        # 무효한 주소: "신내로 16" (실제로는 신내로16길이라는 도로명)

        # 도로명 패턴: OO로, OO길, OO로123길 등
        # 건물번호는 도로명 뒤에 공백 + 숫자로 나타남

        # "OO로 숫자" 형태에서 숫자가 다른 도로명(OO로숫자길)의 일부인지 확인
        # 예: "신내로 16" -> 신내로16길이 존재하므로 무효
        # 예: "신내로16길 33" -> 신내로16길 + 건물번호 33이므로 유효

        # 도로명(로/길) + 공백 + 숫자 패턴 확인
        road_match = re.search(r'((?:로|길))\s+(\d+)(?:-\d+)?(?:\s|$)', addr)
        if not road_match:
            # "OO로 123" 또는 "OO길 45" 형태가 아님 -> 무효
            return False

        # "OO로 숫자" 형태인 경우, 해당 숫자가 "OO로숫자길"의 일부인지 API로 확인
        # 예: "신내로 16" -> "신내로16길"이 존재하면 무효

        # 서울 주소로 확장
        full_addr = f"서울특별시 {addr}" if not addr.startswith('서울') else addr

        # 주소정보누리집 API로 검증
        if self.juso_api_key:
            result = self._validate_with_juso(full_addr)
            if result is not None:
                return result

        # 카카오 API로 검증
        if self.kakao_api_key:
            result = self._validate_with_kakao(full_addr)
            if result is not None:
                return result

        # API 검증 통과하지 못하면 패턴만으로 판단
        return True

    def _validate_with_juso(self, addr: str) -> Optional[bool]:
        """주소정보누리집 API로 주소 검증"""
        try:
            url = 'https://business.juso.go.kr/addrlink/addrLinkApi.do'
            params = {
                'confmKey': self.juso_api_key,
                'currentPage': 1,
                'countPerPage': 1,
                'keyword': addr,
                'resultType': 'json'
            }

            response = requests.get(url, params=params, timeout=10)

            if response.status_code == 200:
                data = response.json()
                results = data.get('results', {})
                common = results.get('common', {})
                total_count = int(common.get('totalCount', 0))

                if total_count == 0:
                    return False  # 검색 결과 없음 = 유효하지 않은 주소

                juso_list = results.get('juso', [])
                if juso_list:
                    juso = juso_list[0]

                    # 검색된 도로명이 입력 주소와 일치하는지 확인
                    # 예: "신내로 16" 검색 -> "신내로16길 XX"가 나오면 무효
                    road_name_result = juso.get('rn', '')  # 도로명
                    bldg_main = juso.get('buldMnnm', '')  # 건물본번

                    # 입력 주소에서 도로명 추출
                    input_road_match = re.search(r'([가-힣]+(?:\d+)?(?:로|길))', addr)
                    if input_road_match:
                        input_road = input_road_match.group(1)
                        # 검색 결과의 도로명과 입력 도로명이 다르면 무효
                        # 예: 입력 "신내로", 결과 "신내로16길" -> 다름 -> 무효
                        if road_name_result and input_road != road_name_result:
                            return False

                    # 건물번호가 있는지 확인
                    if bldg_main and bldg_main != '0':
                        return True
                    # 건물명이 있는지 확인
                    bldg_name = juso.get('bdNm', '')
                    if bldg_name:
                        return True
                    return False

        except Exception:
            pass

        return None  # API 오류 시 None 반환

    def _validate_with_kakao(self, addr: str) -> Optional[bool]:
        """카카오 API로 주소 검증"""
        try:
            headers = {'Authorization': f'KakaoAK {self.kakao_api_key}'}
            url = 'https://dapi.kakao.com/v2/local/search/address.json'
            params = {'query': addr}

            response = requests.get(url, headers=headers, params=params, timeout=5)

            if response.status_code == 200:
                data = response.json()
                documents = data.get('documents', [])

                if not documents:
                    return False  # 검색 결과 없음

                doc = documents[0]
                road_addr = doc.get('road_address', {})

                if road_addr:
                    # 검색된 도로명과 입력 도로명이 일치하는지 확인
                    road_name_result = road_addr.get('road_name', '')

                    # 입력 주소에서 도로명 추출
                    input_road_match = re.search(r'([가-힣]+(?:\d+)?(?:로|길))', addr)
                    if input_road_match:
                        input_road = input_road_match.group(1)
                        # 검색 결과의 도로명과 입력 도로명이 다르면 무효
                        if road_name_result and input_road != road_name_result:
                            return False

                    building_name = road_addr.get('building_name', '')
                    main_building_no = road_addr.get('main_building_no', '')
                    if building_name or (main_building_no and main_building_no != '0'):
                        return True

                return False  # 도로명 주소 없거나 건물번호 없음

        except Exception:
            pass

        return None  # API 오류 시 None 반환

    def _extract_road_from_full(self, addr: str) -> Optional[str]:
        """전체 주소에서 도로명 추출"""
        # 패턴: 구 + 도로명(로/길) + 번호
        road_pattern = re.compile(r'([가-힣]+구)\s+([가-힣]+(?:\d+)?(?:로|길))\s*(\d+(?:-\d+)?)')
        match = road_pattern.search(addr)

        if match:
            gu, road_name, num = match.groups()
            return f"{gu} {road_name} {num}"

        return None

    def _extract_jibun_from_full(self, addr: str) -> Optional[str]:
        """전체 주소에서 지번 추출"""
        # 패턴: 구 + 동/리/가 + 번지
        lot_pattern = re.compile(r'([가-힣]+구)\s+([가-힣]+(?:\d+)?[동리가])\s+(\d+(?:-\d+)?)')
        match = lot_pattern.search(addr)

        if match:
            gu, dong, num = match.groups()
            return f"{gu} {dong} {num}"

        return None

    def _jibun_to_road(self, jibun_address: str) -> Optional[str]:
        """지번 주소를 도로명 주소로 변환"""
        # 주소정보누리집 API 우선 시도
        if self.juso_api_key:
            result = self._jibun_to_road_juso(jibun_address)
            if result:
                return result

        # 카카오 API 대체
        if self.kakao_api_key:
            result = self._jibun_to_road_kakao(jibun_address)
            if result:
                return result

        return None

    def _jibun_to_road_juso(self, jibun_address: str) -> Optional[str]:
        """주소정보누리집 API로 변환"""
        try:
            url = 'https://business.juso.go.kr/addrlink/addrLinkApi.do'
            params = {
                'confmKey': self.juso_api_key,
                'currentPage': 1,
                'countPerPage': 1,
                'keyword': jibun_address,
                'resultType': 'json'
            }

            response = requests.get(url, params=params, timeout=10)

            if response.status_code == 200:
                data = response.json()
                results = data.get('results', {})
                juso_list = results.get('juso', [])

                if juso_list:
                    road_addr = juso_list[0].get('roadAddrPart1', '')
                    if road_addr:
                        # 서울특별시 제거
                        normalized = road_addr.replace('서울특별시 ', '').replace('서울 ', '')
                        return normalized

        except Exception:
            pass

        return None

    def _jibun_to_road_kakao(self, jibun_address: str) -> Optional[str]:
        """카카오 API로 변환"""
        try:
            headers = {'Authorization': f'KakaoAK {self.kakao_api_key}'}
            url = 'https://dapi.kakao.com/v2/local/search/address.json'
            params = {'query': jibun_address}

            response = requests.get(url, headers=headers, params=params, timeout=5)

            if response.status_code == 200:
                data = response.json()
                documents = data.get('documents', [])

                if documents:
                    road_address = documents[0].get('road_address')
                    if road_address:
                        road_name = road_address.get('address_name', '')
                        if road_name:
                            normalized = road_name.replace('서울특별시 ', '').replace('서울 ', '')
                            return normalized

        except Exception:
            pass

        return None


def main():
    """테스트"""
    normalizer = AddressNormalizer()

    # API 키 확인
    if normalizer.juso_api_key:
        print("[OK] 주소정보누리집 API 키 설정됨")
    else:
        print("[경고] 주소정보누리집 API 키 없음")

    if normalizer.kakao_api_key:
        print("[OK] 카카오 API 키 설정됨")
    else:
        print("[경고] 카카오 API 키 없음")


if __name__ == '__main__':
    main()
