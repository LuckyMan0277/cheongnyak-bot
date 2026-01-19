#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GH 공고게시판 모집공고 확인 모듈

역할:
- GH 경기주택도시공사 청약센터(apply.gh.or.kr)에서 모집공고 목록 수집
- "입주자 모집공고" 또는 "입주자모집공고" 포함, "경쟁률" 또는 "발표" 제외 필터링
- 상세 페이지에서 소재지 직접 추출 (첨부파일 다운로드 불필요)
"""

import re
import time
from dataclasses import dataclass, field
from typing import List, Set, Optional
from pathlib import Path
from playwright.sync_api import Page


@dataclass
class GHNotice:
    """GH 모집공고 정보"""
    title: str
    pbanc_no: str = ''  # 공고 번호
    addresses: List[str] = field(default_factory=list)  # 소재지 목록


class GHNoticeChecker:
    """GH 경기주택도시공사 청약센터 모집공고 확인"""

    # apply.gh.or.kr 임대주택 목록
    BASE_URL = 'https://apply.gh.or.kr/sb/sr/sr7150/selectPbancRentHouseList.do'

    def __init__(self, max_pages: int = 1):
        """
        Args:
            max_pages: 사용하지 않음 (apply.gh.or.kr은 단일 페이지)
        """
        self.max_pages = max_pages
        self.logs_dir = Path('logs')
        self.log_file = self.logs_dir / 'gh_notice.log'
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def get_seen_notices(self) -> Set[str]:
        """이미 처리된 공고 목록 로드"""
        if not self.log_file.exists():
            return set()
        with open(self.log_file, 'r', encoding='utf-8') as f:
            return set(line.strip() for line in f if line.strip())

    def mark_as_seen(self, title: str):
        """공고를 처리됨으로 표시"""
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(f"{title}\n")

    def collect_notices(self, page: Page, skip_seen: bool = True) -> List[GHNotice]:
        """
        모집공고 목록 수집 (apply.gh.or.kr 사용)

        Args:
            page: Playwright 페이지
            skip_seen: 이미 처리된 공고 스킵 여부

        Returns:
            모집공고 리스트
        """
        seen_notices = self.get_seen_notices() if skip_seen else set()

        print("[GHNoticeChecker] apply.gh.or.kr 공고 목록 확인 중...")
        page.goto(self.BASE_URL, wait_until='networkidle', timeout=30000)
        time.sleep(2)

        notices = self._collect_from_page(page, seen_notices)
        print(f"  -> 발견된 모집공고: {len(notices)}개")

        return notices

    def navigate_to_detail(self, page: Page, notice: GHNotice) -> bool:
        """
        공고 상세 페이지로 이동 (apply.gh.or.kr)

        Args:
            page: Playwright 페이지
            notice: 공고 정보

        Returns:
            성공 여부
        """
        try:
            # 목록 페이지로 이동
            page.goto(self.BASE_URL, wait_until='networkidle', timeout=30000)
            time.sleep(2)

            # 해당 공고 링크 클릭
            link = page.locator(f'table tbody tr td a:has-text("{notice.title[:30]}")')
            if link.count() > 0:
                link.first.click()
                page.wait_for_load_state('networkidle')
                time.sleep(2)
                return True
            return False
        except Exception as e:
            print(f"[GHNoticeChecker] 상세 페이지 이동 실패: {e}")
            return False

    def extract_addresses(self, page: Page) -> List[str]:
        """
        상세 페이지에서 모든 단지의 소재지 추출

        Args:
            page: Playwright 페이지 (상세 페이지 상태)

        Returns:
            소재지 목록
        """
        addresses = []

        try:
            # 모든 탭을 가져온 후 is_visible()로 보이는 탭만 필터링
            # (일부 공고는 탭이 100개 이상이지만 화면에 보이는 것만 클릭 가능)
            all_tabs = page.locator('[onclick*="fn_chgSn"]').all()
            tab_elements = [tab for tab in all_tabs if tab.is_visible()]

            if tab_elements:
                # 여러 단지가 있는 경우
                print(f"    [GH] 단지 탭: {len(tab_elements)}개 (전체: {len(all_tabs)}개)")

                for i, tab in enumerate(tab_elements):
                    try:
                        # 탭 클릭하여 단지 전환 (짧은 타임아웃)
                        tab.click(timeout=3000)
                        time.sleep(0.5)

                        # 소재지 추출
                        addr = self._extract_current_address(page)
                        if addr and addr not in addresses:
                            addresses.append(addr)
                    except Exception:
                        # 클릭 불가한 탭은 스킵
                        continue

                if addresses:
                    print(f"    [GH] 추출된 고유 소재지: {len(addresses)}개")
            else:
                # 단일 단지인 경우
                addr = self._extract_current_address(page)
                if addr:
                    addresses.append(addr)
                    print(f"    [GH] 소재지: {addr[:50]}...")

        except Exception as e:
            print(f"    [GH] 소재지 추출 오류: {e}")

        return addresses

    def _extract_current_address(self, page: Page) -> Optional[str]:
        """현재 선택된 단지의 소재지 추출"""
        try:
            rows = page.locator('tr').all()
            for row in rows:
                # 행의 모든 th, td 셀 가져오기
                ths = row.locator('th').all()
                tds = row.locator('td').all()

                # 방식 1: th/td 쌍이 여러 개인 경우 (th, td, th, td 구조)
                # 소재지 th를 찾아서 그 다음 td 값 추출
                for i, th in enumerate(ths):
                    if '소재지' in th.inner_text():
                        # 같은 인덱스의 td 또는 다음 td에서 주소 추출
                        if i < len(tds):
                            addr = tds[i].inner_text().strip()
                            addr = addr.replace('\n', ' ').replace('\t', ' ')
                            addr = re.sub(r'\s+', ' ', addr).strip()
                            if addr and len(addr) > 5:
                                return addr

                # 방식 2: 단일 th/td 쌍인 경우 (기존 방식)
                if len(ths) == 1 and '소재지' in ths[0].inner_text():
                    if len(tds) >= 1:
                        addr = tds[0].inner_text().strip()
                        addr = addr.replace('\n', ' ').replace('\t', ' ')
                        addr = re.sub(r'\s+', ' ', addr).strip()
                        if addr and len(addr) > 5:
                            return addr
        except Exception:
            pass
        return None

    def _collect_from_page(self, page: Page, seen_notices: Set[str]) -> List[GHNotice]:
        """페이지에서 모집공고 수집"""
        notices = []
        seen_titles = set()

        # apply.gh.or.kr 테이블 구조
        rows = page.locator('table tbody tr').all()

        for row in rows:
            try:
                # 공고명 링크 찾기
                title_link = row.locator('td a').first
                if title_link.count() == 0:
                    continue

                title = title_link.inner_text().strip()

                # 제목 정규화
                title = title.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
                title = re.sub(r'\s+', ' ', title).strip()

                # 중복 방지
                if title in seen_titles:
                    continue
                seen_titles.add(title)

                # 필터링: "입주자모집공고" 또는 "입주자 모집공고" 또는 "예비입주자" 포함
                title_no_space = title.replace(' ', '')
                if not any(kw in title_no_space for kw in ['입주자모집공고', '예비입주자', '모집공고']):
                    continue

                # 필터링: "경쟁률" 또는 "발표" 제외
                if '경쟁률' in title or '발표' in title:
                    continue

                # 이미 처리된 공고 스킵
                if title in seen_notices:
                    continue

                notices.append(GHNotice(title=title))

            except Exception:
                continue

        return notices
