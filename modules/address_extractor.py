#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
주소 추출 모듈

역할:
- PDF, Excel 파일에서 지번주소와 도로명주소 추출
- 파일명에서도 주소 추출
- 표 데이터에서 '주소' 컬럼 인식하여 추출
"""

import re
from pathlib import Path
from typing import List, Set, Dict
from dataclasses import dataclass


@dataclass
class ExtractedAddresses:
    """추출된 주소 데이터"""
    jibun_addresses: List[str]  # 지번 주소 (동 번지 형태)
    road_addresses: List[str]   # 도로명 주소 (구 도로명 번호 형태)
    full_addresses: List[str]   # 표에서 추출한 전체 주소


class AddressExtractor:
    """파일에서 주소 추출"""

    def __init__(self):
        # 지번 주소 패턴 (파일 내용용 - 엄격)
        self.lot_pattern_strict = re.compile(r'[가-힣]{2,}동\s+\d{1,4}(?:-\d{1,4})?')

        # 지번 주소 패턴 (파일명용 - 관대)
        self.lot_pattern_filename = re.compile(r'[가-힣]+(?:\d+)?[동리가]\s+\d{1,4}(?:-\d{1,4})?')

        # 도로명 주소 패턴
        self.road_patterns = [
            re.compile(r'[가-힣]+구\s+[가-힣]+(?:\d+)?(?:로|길)\s*\d+(?:-\d+)?'),
            re.compile(r'서울(?:특별시)?\s+[가-힣]+구\s+[가-힣]+(?:\d+)?(?:로|길)\s*\d+(?:-\d+)?'),
        ]

        # 제외 패턴
        self.exclude_patterns = re.compile(r'직선거리|도보거리|[A-Za-z]+\s+\d')

    def extract_from_files(self, files: List[Path]) -> ExtractedAddresses:
        """
        여러 파일에서 주소 추출

        Args:
            files: 파일 경로 리스트

        Returns:
            ExtractedAddresses 객체
        """
        all_jibun = set()
        all_road = set()
        all_full = []

        for file_path in files:
            try:
                # 파일명에서 추출
                filename_addresses = self._extract_from_filename(file_path)
                all_jibun.update(filename_addresses)

                # 파일 내용에서 추출
                suffix = file_path.suffix.lower()

                if suffix == '.pdf':
                    jibun, road, full = self._extract_from_pdf(file_path)
                    all_jibun.update(jibun)
                    all_road.update(road)
                    all_full.extend(full)

                elif suffix in ['.xlsx', '.xls']:
                    jibun, road, full = self._extract_from_excel(file_path)
                    all_jibun.update(jibun)
                    all_road.update(road)
                    all_full.extend(full)

            except Exception as e:
                print(f"  [AddressExtractor] {file_path.name} 파싱 오류: {e}")
                continue

        # 정규화
        normalized_jibun = self._normalize_addresses(all_jibun)
        normalized_road = self._normalize_addresses(all_road)

        return ExtractedAddresses(
            jibun_addresses=sorted(normalized_jibun),
            road_addresses=sorted(normalized_road),
            full_addresses=all_full
        )

    def _extract_from_filename(self, file_path: Path) -> Set[str]:
        """파일명에서 지번 추출"""
        addresses = set()
        filename = file_path.stem

        matches = self.lot_pattern_filename.findall(filename)
        for match in matches:
            if not self.exclude_patterns.search(match):
                addresses.add(match)

        return addresses

    def _extract_from_pdf(self, file_path: Path) -> tuple:
        """PDF에서 주소 추출"""
        import pdfplumber

        jibun = set()
        road = set()
        full = []

        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                # 표에서 주소 추출
                tables = page.extract_tables()
                for table in tables:
                    if not table or len(table) < 2:
                        continue

                    # 헤더에서 '주소' 컬럼 찾기
                    header = [str(cell) if cell else '' for cell in table[0]]
                    addr_col = -1
                    for i, h in enumerate(header):
                        if '주소' in h:
                            addr_col = i
                            break

                    if addr_col >= 0:
                        for row in table[1:]:
                            if len(row) > addr_col and row[addr_col]:
                                addr = str(row[addr_col]).strip()
                                if addr and '서울' in addr:
                                    full.append(addr)

                # 텍스트에서 추출
                text = page.extract_text() or ''

                # 지번 주소
                matches = self.lot_pattern_strict.findall(text)
                for match in matches:
                    if not self.exclude_patterns.search(match):
                        jibun.add(match)

                # 도로명 주소
                for pattern in self.road_patterns:
                    matches = pattern.findall(text)
                    for match in matches:
                        normalized = re.sub(r'\s+', ' ', match).strip()
                        normalized = normalized.replace('서울특별시 ', '').replace('서울 ', '')
                        road.add(normalized)

        return jibun, road, full

    def _extract_from_excel(self, file_path: Path) -> tuple:
        """Excel에서 주소 추출"""
        import pandas as pd

        jibun = set()
        road = set()
        full = []

        df_dict = pd.read_excel(file_path, sheet_name=None, header=None, dtype=str)

        for sheet_name, df in df_dict.items():
            for value in df.to_numpy().flatten():
                if value is None or (isinstance(value, float) and pd.isna(value)):
                    continue
                value_str = str(value)

                # 지번 주소
                matches = self.lot_pattern_strict.findall(value_str)
                for match in matches:
                    if not self.exclude_patterns.search(match):
                        jibun.add(match)

                # 도로명 주소
                for pattern in self.road_patterns:
                    matches = pattern.findall(value_str)
                    for match in matches:
                        normalized = re.sub(r'\s+', ' ', match).strip()
                        normalized = normalized.replace('서울특별시 ', '').replace('서울 ', '')
                        road.add(normalized)

        return jibun, road, full

    def _normalize_addresses(self, addresses: Set[str]) -> Set[str]:
        """주소 정규화 (공백 통일)"""
        normalized = set()
        for addr in addresses:
            norm = re.sub(r'\s+', ' ', addr).strip()
            if norm:
                normalized.add(norm)
        return normalized


def main():
    """테스트"""
    extractor = AddressExtractor()
    print("AddressExtractor 초기화 완료")


if __name__ == '__main__':
    main()
