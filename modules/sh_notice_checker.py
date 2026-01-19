#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SH 공고게시판 모집공고 확인 모듈

역할:
- SH 서울주택도시공사 공고게시판에서 모집공고 목록 수집
- "입주자 모집공고" 또는 "입주자모집공고" 포함, "경쟁률" 또는 "발표" 제외 필터링
- 페이지네이션 지원 (기본 3페이지)
"""

import re
import time
from dataclasses import dataclass
from typing import List, Set, Optional
from pathlib import Path
from playwright.sync_api import Page


@dataclass
class Notice:
    """모집공고 정보"""
    title: str
    onclick: str
    seq: Optional[str] = None

    def __post_init__(self):
        """onclick에서 seq 추출"""
        if self.onclick and 'getDetailView' in self.onclick:
            match = re.search(r"getDetailView\('(\d+)'\)", self.onclick)
            if match:
                self.seq = match.group(1)


class SHNoticeChecker:
    """SH 공고게시판 모집공고 확인"""

    BASE_URL = 'https://www.i-sh.co.kr/app/lay2/program/S48T1581C563/www/brd/m_247/list.do'

    def __init__(self, max_pages: int = 3):
        """
        Args:
            max_pages: 크롤링할 최대 페이지 수
        """
        self.max_pages = max_pages
        self.logs_dir = Path('logs')
        self.log_file = self.logs_dir / 'sh_notice.log'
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

    def collect_notices(self, page: Page, skip_seen: bool = True) -> List[Notice]:
        """
        모집공고 목록 수집 (외부에서 page 전달)

        Args:
            page: Playwright 페이지
            skip_seen: 이미 처리된 공고 스킵 여부

        Returns:
            모집공고 리스트
        """
        seen_notices = self.get_seen_notices() if skip_seen else set()
        notices = []

        for page_num in range(1, self.max_pages + 1):
            print(f"[SHNoticeChecker] {page_num}페이지 확인 중...")

            # 페이지 이동
            if page_num == 1:
                page.goto(self.BASE_URL, wait_until='domcontentloaded', timeout=30000)
            else:
                self._go_to_page(page, page_num)

            time.sleep(2)

            # 공고 수집
            page_notices = self._collect_from_page(page, seen_notices)
            notices.extend(page_notices)
            print(f"  -> 발견된 모집공고: {len(page_notices)}개")

        return notices

    def navigate_to_detail(self, page: Page, notice: Notice) -> bool:
        """
        공고 상세 페이지로 이동

        Args:
            page: Playwright 페이지
            notice: 공고 정보

        Returns:
            성공 여부
        """
        if not notice.seq:
            return False

        try:
            with page.expect_navigation(timeout=10000):
                page.evaluate(f"getDetailView('{notice.seq}')")
            page.wait_for_load_state('domcontentloaded')
            time.sleep(2)
            return True
        except Exception as e:
            print(f"[SHNoticeChecker] 상세 페이지 이동 실패: {e}")
            return False

    def _go_to_page(self, page: Page, page_num: int):
        """페이지네이션으로 특정 페이지로 이동"""
        try:
            page_links = page.locator('div.page a[onclick*="getPaging"]').all()

            for link in page_links:
                text = link.inner_text().strip()
                onclick = link.get_attribute('onclick') or ''

                if text == str(page_num) and f'getPaging({page_num},' in onclick:
                    try:
                        with page.expect_navigation(timeout=5000):
                            link.click()
                    except:
                        link.click()
                    time.sleep(2)
                    return
        except Exception as e:
            print(f"[SHNoticeChecker] 페이지 이동 실패: {e}")

    def _collect_from_page(self, page: Page, seen_notices: Set[str]) -> List[Notice]:
        """페이지에서 모집공고 수집"""
        notices = []
        rows = page.locator('table tbody tr').all()

        for row in rows:
            try:
                title_elem = row.locator('a').first
                if title_elem.count() == 0:
                    continue

                title = title_elem.inner_text().strip()

                # 제목 정규화
                title = title.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
                title = re.sub(r'^NEW\s*', '', title)
                title = re.sub(r'\s+', ' ', title).strip()

                # 필터링: "입주자모집공고" 또는 "입주자 모집공고" 포함
                title_no_space = title.replace(' ', '')
                if '입주자모집공고' not in title_no_space:
                    continue

                # 필터링: "경쟁률" 또는 "발표" 제외
                if '경쟁률' in title or '발표' in title:
                    continue

                # 이미 처리된 공고 스킵
                if title in seen_notices:
                    continue

                onclick = title_elem.get_attribute('onclick') or ''
                notices.append(Notice(title=title, onclick=onclick))

            except Exception:
                continue

        return notices
