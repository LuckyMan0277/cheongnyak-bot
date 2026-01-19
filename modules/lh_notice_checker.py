#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LH 공고게시판 모집공고 확인 모듈

역할:
- LH 한국토지주택공사 청약플러스에서 모집공고 목록 수집
- "입주자 모집공고" 또는 "입주자모집공고" 포함, "경쟁률" 또는 "발표" 제외 필터링
- LH는 단일 페이지에 모든 공고 표시 (페이지네이션 없음)
"""

import re
import time
from dataclasses import dataclass
from typing import List, Set, Optional
from pathlib import Path
from playwright.sync_api import Page


@dataclass
class LHNotice:
    """LH 모집공고 정보"""
    title: str
    pan_id: str  # 공고 ID
    ccr_cnnt_sys_ds_cd: str = ''
    upp_ais_tp_cd: str = ''
    ais_tp_cd: str = ''


class LHNoticeChecker:
    """LH 청약플러스 모집공고 확인"""

    BASE_URL = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancList.do?mi=1026'

    def __init__(self, max_pages: int = 1):
        """
        Args:
            max_pages: 사용하지 않음 (LH는 단일 페이지)
        """
        self.max_pages = max_pages  # 호환성 유지
        self.logs_dir = Path('logs')
        self.log_file = self.logs_dir / 'lh_notice.log'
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

    def collect_notices(self, page: Page, skip_seen: bool = True) -> List[LHNotice]:
        """
        모집공고 목록 수집 (LH는 단일 페이지)

        Args:
            page: Playwright 페이지
            skip_seen: 이미 처리된 공고 스킵 여부

        Returns:
            모집공고 리스트
        """
        seen_notices = self.get_seen_notices() if skip_seen else set()

        print("[LHNoticeChecker] 공고 목록 확인 중...")
        page.goto(self.BASE_URL, wait_until='networkidle', timeout=30000)
        time.sleep(2)

        # 공고 수집 (단일 페이지)
        notices = self._collect_from_page(page, seen_notices)
        print(f"  -> 발견된 모집공고: {len(notices)}개")

        return notices

    def navigate_to_detail(self, page: Page, notice: LHNotice) -> bool:
        """
        공고 상세 페이지로 이동

        Args:
            page: Playwright 페이지
            notice: 공고 정보

        Returns:
            성공 여부
        """
        if not notice.pan_id:
            return False

        try:
            # 해당 공고의 링크 찾아서 클릭 (a 태그)
            link = page.locator(f'a.wrtancInfoBtn[data-id1="{notice.pan_id}"]')
            if link.count() > 0:
                link.first.click()
                page.wait_for_load_state('domcontentloaded')
                time.sleep(3)
                return True
            return False
        except Exception as e:
            print(f"[LHNoticeChecker] 상세 페이지 이동 실패: {e}")
            return False

    def _collect_from_page(self, page: Page, seen_notices: Set[str]) -> List[LHNotice]:
        """페이지에서 모집공고 수집"""
        notices = []
        seen_pan_ids = set()  # pan_id 중복 방지

        # LH는 a.wrtancInfoBtn 사용 (table tbody tr 내)
        rows = page.locator('table tbody tr').all()

        for row in rows:
            try:
                # 공고명 링크 찾기 (a 태그)
                link = row.locator('a.wrtancInfoBtn')
                if link.count() == 0:
                    continue

                # 데이터 속성에서 ID 추출 (먼저 확인하여 중복 방지)
                pan_id = link.get_attribute('data-id1') or ''
                if not pan_id or pan_id in seen_pan_ids:
                    continue
                seen_pan_ids.add(pan_id)

                title = link.inner_text().strip()

                # 제목 정규화
                title = title.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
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

                ccr_cnnt_sys_ds_cd = link.get_attribute('data-id2') or ''
                upp_ais_tp_cd = link.get_attribute('data-id3') or ''
                ais_tp_cd = link.get_attribute('data-id4') or ''

                notices.append(LHNotice(
                    title=title,
                    pan_id=pan_id,
                    ccr_cnnt_sys_ds_cd=ccr_cnnt_sys_ds_cd,
                    upp_ais_tp_cd=upp_ais_tp_cd,
                    ais_tp_cd=ais_tp_cd
                ))

            except Exception:
                continue

        return notices
