#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 지도 저장 모듈

역할:
- 주소 목록을 네이버 지도에서 검색하여 저장
- 공고명으로 폴더 생성
- 폴더가 없으면 자동 생성
"""

import time
from pathlib import Path
from typing import List, Optional
from urllib.parse import quote
from playwright.sync_api import Page, BrowserContext
from dataclasses import dataclass


@dataclass
class SaveResult:
    """저장 결과"""
    total: int
    success: int
    fail: int
    failed_addresses: List[str]
    folder_share_url: Optional[str] = None  # 폴더 공유 링크


class NaverMapSaver:
    """네이버 지도 주소 저장"""

    def __init__(self, page: Page, folder_name: str):
        """
        Args:
            page: Playwright 페이지 (로그인된 상태)
            folder_name: 저장할 폴더명
        """
        self.page = page
        self.folder_name = folder_name
        self.success_count = 0
        self.fail_count = 0
        self.failed_addresses = []
        self.folder_created = False
        self.folder_share_url = None

    def save_addresses(self, addresses: List[str]) -> SaveResult:
        """
        주소 목록을 네이버 지도에 저장

        Args:
            addresses: 주소 리스트

        Returns:
            저장 결과
        """
        total = len(addresses)
        print(f"[NaverMapSaver] {total}개 주소를 '{self.folder_name}' 폴더에 저장 시작")

        for idx, address in enumerate(addresses, 1):
            result = self._save_single(address, idx, total)
            if result:
                self.success_count += 1
            else:
                self.fail_count += 1
                self.failed_addresses.append(address)

            time.sleep(1.5)

        # 저장 완료 후 폴더 공유 링크 추출
        if self.success_count > 0:
            self.folder_share_url = self._get_folder_share_url()

        return SaveResult(
            total=total,
            success=self.success_count,
            fail=self.fail_count,
            failed_addresses=self.failed_addresses,
            folder_share_url=self.folder_share_url
        )

    def _save_single(self, address: str, idx: int, total: int) -> bool:
        """단일 주소 저장"""
        try:
            # 주소 확장
            if not address.startswith('서울'):
                address = f"서울특별시 {address}"

            print(f"  [{idx}/{total}] {address[:35]}...", end=' ')

            # 네이버 지도 홈으로 이동 (첫 번째 주소만)
            if idx == 1 or 'map.naver.com' not in self.page.url:
                self.page.goto("https://map.naver.com/p/", wait_until='domcontentloaded', timeout=20000)
                time.sleep(2)

            # 검색창에 입력
            if not self._search_address(address):
                print("검색 실패")
                return False

            time.sleep(3)

            # 로그인 체크
            if 'nid.naver.com' in self.page.url:
                print("로그인 필요")
                return False

            # 저장 버튼 클릭 (주소 상세 패널의 btn_favorite)
            if not self._click_save_button():
                print("저장 버튼 없음")
                return False

            time.sleep(2)

            # 폴더 선택 또는 생성
            if self._select_or_create_folder():
                print("OK")
                return True
            else:
                print("폴더 선택 실패")
                return False

        except Exception as e:
            print(f"오류: {str(e)[:30]}")
            return False

    def _search_address(self, address: str) -> bool:
        """검색창에 주소 입력하여 검색"""
        try:
            # 검색창 찾기
            search_input_selectors = [
                'input.input_search',
                '#input_search',
                'input[placeholder*="검색"]',
                '.search_box input',
                'input[type="text"]',
            ]

            search_input = None
            for selector in search_input_selectors:
                try:
                    inp = self.page.locator(selector).first
                    if inp.count() > 0 and inp.is_visible(timeout=2000):
                        search_input = inp
                        break
                except:
                    continue

            if not search_input:
                return False

            # 검색창 클릭 후 기존 내용 지우고 입력
            search_input.click()
            time.sleep(0.3)
            search_input.fill('')
            time.sleep(0.2)
            search_input.fill(address)
            time.sleep(0.5)

            # 엔터키로 검색
            search_input.press('Enter')
            time.sleep(2)

            return True

        except Exception as e:
            print(f"검색 오류: {e}")
            return False

    def _click_save_button(self) -> bool:
        """저장 버튼 클릭 (iframe 내부의 장소 상세 패널)"""
        time.sleep(2)

        # 저장 버튼 셀렉터
        save_selectors = [
            'button.btn_favorite',
            'button[class*="favorite"]',
            '[aria-label*="저장"]',
        ]

        # 1. 먼저 메인 페이지에서 찾기
        for selector in save_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=1000):
                    btn.click()
                    time.sleep(1)
                    return True
            except:
                continue

        # 2. iframe 내부에서 찾기
        try:
            iframes = self.page.locator('iframe').all()
            for iframe in iframes:
                try:
                    src = iframe.get_attribute('src') or ''
                    # 장소 상세 iframe (pcmap.place.naver.com/place/)
                    if 'place.naver.com/place/' in src and '/list' not in src:
                        frame = iframe.content_frame()
                        if frame:
                            for selector in save_selectors:
                                try:
                                    btn = frame.locator(selector).first
                                    if btn.count() > 0 and btn.is_visible(timeout=2000):
                                        btn.click()
                                        time.sleep(1)
                                        return True
                                except:
                                    continue
                except:
                    continue
        except:
            pass

        return False

    def _select_or_create_folder(self) -> bool:
        """폴더 선택 또는 생성 (save-widget 다이얼로그)"""
        time.sleep(1)

        try:
            # 이미 폴더가 생성되어 있으면 폴더 선택만
            if self.folder_created:
                return self._select_existing_folder()

            # 먼저 기존 폴더가 있는지 확인하고 선택
            if self._select_existing_folder():
                return True

            # 폴더 없음 - 새로 생성
            # 폴더 생성 후 자동으로 해당 폴더가 선택된 상태가 됨
            if self._create_folder():
                self.folder_created = True
                # 바로 저장 버튼 클릭
                self._click_save_btn()
                return True

            return False

        except Exception as e:
            print(f"폴더 선택 오류: {e}")
            return False

    def _select_existing_folder(self) -> bool:
        """기존 폴더 선택 (폴더 이름으로 매칭)"""
        try:
            time.sleep(1)

            # 폴더 리스트에서 모든 폴더 항목 가져오기
            folder_items = self.page.locator('.swt-save-group-list .swt-save-group-item').all()

            for item in folder_items:
                try:
                    # 폴더 이름 가져오기
                    name_elem = item.locator('strong.swt-save-group-name')
                    if name_elem.count() == 0:
                        continue

                    folder_text = name_elem.inner_text().strip()
                    # "폴더명" 접두사 제거 (swt-blind 요소 텍스트가 포함됨)
                    if folder_text.startswith('폴더명'):
                        folder_text = folder_text[3:].strip()

                    # 폴더 이름 비교
                    # 네이버 지도가 긴 이름을 자르고 ...을 붙이므로 제거 후 비교
                    folder_text_clean = folder_text.rstrip('..').rstrip('.')

                    # 폴더명이 잘렸으면 target_name이 folder_text_clean으로 시작하는지 확인
                    # 폴더명이 안 잘렸으면 완전 일치 확인
                    if self.folder_name.startswith(folder_text_clean) or folder_text_clean == self.folder_name:
                        # 폴더 버튼 클릭
                        btn = item.locator('button.swt-save-group-info')
                        if btn.count() > 0:
                            btn.click()
                            time.sleep(1)
                            # 저장 버튼 클릭
                            self._click_save_btn()
                            print(f"(기존 폴더 사용) ", end='')
                            return True
                except:
                    continue

            return False
        except:
            return False

    def _click_save_btn(self):
        """하단 저장 버튼 클릭"""
        try:
            save_btn = self.page.locator('.swt-save-btn-area button').first
            if save_btn.count() > 0 and save_btn.is_visible(timeout=2000):
                save_btn.click()
                time.sleep(1)
        except:
            pass

    def _close_save_widget(self):
        """save-widget 닫기"""
        time.sleep(1)

        # 오버레이가 있으면 닫기 (X 버튼 또는 오버레이 클릭)
        close_selectors = [
            '.swt-save-widget-wrap button[class*="close"]',
            '.swt-save-overlay',
            'button[aria-label="닫기"]',
        ]

        for selector in close_selectors:
            try:
                elem = self.page.locator(selector).first
                if elem.count() > 0 and elem.is_visible(timeout=1000):
                    elem.click()
                    time.sleep(0.5)
                    return
            except:
                continue

        # ESC 키로 닫기 시도
        try:
            self.page.keyboard.press('Escape')
            time.sleep(0.5)
        except:
            pass

    def _create_folder(self) -> bool:
        """새 폴더 생성 (폴더만 생성, 저장은 별도)"""
        try:
            # 새 리스트 버튼 찾기
            new_list_btn = self.page.locator('button.swt-save-group-add-btn').first
            if new_list_btn.count() == 0:
                new_list_btn = self.page.locator('button:has-text("새 리스트 만들기")').first

            if new_list_btn.count() == 0 or not new_list_btn.is_visible(timeout=2000):
                print("새 리스트 버튼 없음 ", end='')
                return False

            new_list_btn.click()
            time.sleep(2)

            # 폴더명 입력 (20자 제한)
            folder_name_truncated = self.folder_name[:20]
            name_input = self.page.locator('input#swt-save-input-folderview-list').first
            if name_input.count() == 0:
                name_input = self.page.locator('.swt-save-folder-name-input input.swt-input-text').first

            if name_input.count() == 0 or not name_input.is_visible(timeout=2000):
                print("입력란 없음 ", end='')
                return False

            name_input.click()
            time.sleep(0.3)
            name_input.fill('')
            time.sleep(0.2)
            name_input.fill(folder_name_truncated)
            time.sleep(0.5)

            # 공개 범위: "일부 공개" 선택 - 스크롤 영역 내에서 찾기
            scroll_area = self.page.locator('.swt-save-scroll-area').first
            if scroll_area.count() > 0:
                # 스크롤 다운해서 공개 범위 옵션 보이게
                scroll_area.evaluate('el => el.scrollTop = 200')
                time.sleep(0.5)

            # label 클릭으로 일부 공개 선택
            partial_label = self.page.locator('label:has(input[value="partial"])').first
            if partial_label.count() > 0:
                partial_label.scroll_into_view_if_needed()
                time.sleep(0.3)
                partial_label.click()
                time.sleep(0.5)

            # 완료 버튼 클릭 (button.swt-complete-btn)
            complete_btn = self.page.locator('button.swt-complete-btn').first
            if complete_btn.count() == 0:
                complete_btn = self.page.locator('.swt-complete-btn-area button').first
            if complete_btn.count() == 0:
                complete_btn = self.page.locator('button:has-text("완료")').first

            if complete_btn.count() > 0:
                complete_btn.scroll_into_view_if_needed()
                time.sleep(0.3)
                if complete_btn.is_visible(timeout=2000):
                    complete_btn.click()
                    time.sleep(2)
                    print(f"(새 폴더 생성) ", end='')
                    return True

            # 완료 버튼 못 찾으면 엔터키로 시도
            self.page.keyboard.press('Enter')
            time.sleep(2)
            print(f"(새 폴더 생성) ", end='')
            return True

        except Exception as e:
            print(f"폴더 생성 오류: {e} ", end='')
            return False

    def _click_save_confirm(self) -> bool:
        """저장 확인 버튼 클릭"""
        confirm_selectors = [
            'button:has-text("저장")',
            'button:has-text("확인")',
            'button:has-text("완료")',
            '[class*="save"]',
            '[class*="confirm"]',
            '[class*="submit"]',
        ]

        for selector in confirm_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=2000):
                    btn.click()
                    time.sleep(1.5)
                    return True
            except:
                continue

        # 확인 버튼 없이 폴더 클릭만으로 저장되는 경우도 있음
        return True

    def _get_folder_share_url(self, debug: bool = True) -> Optional[str]:
        """폴더 공유 링크 추출"""
        try:
            print(f"  [링크 추출] 폴더 공유 URL 추출 중...", end=' ')

            # 내 장소 페이지로 이동
            self.page.goto("https://map.naver.com/p/my-place/favorite", wait_until='domcontentloaded', timeout=20000)
            time.sleep(3)

            # 디버그: HTML 저장
            if debug:
                html = self.page.content()
                with open("debug_my_place.html", "w", encoding="utf-8") as f:
                    f.write(html)
                print(f"(HTML 저장됨) ", end='')

            # 폴더 목록에서 해당 폴더 찾기
            folder_items = self.page.locator('.place_list .item_place, .my_place_list .place_item, [class*="folder"] li').all()

            # 폴더 이름으로 찾기 (20자로 잘린 이름 고려)
            folder_name_truncated = self.folder_name[:20]

            for item in folder_items:
                try:
                    item_text = item.inner_text()
                    if folder_name_truncated in item_text or self.folder_name in item_text:
                        # 폴더 클릭
                        item.click()
                        time.sleep(2)
                        break
                except:
                    continue

            # 공유 버튼 클릭
            share_selectors = [
                'button[aria-label*="공유"]',
                'button:has-text("공유")',
                '.btn_share',
                '[class*="share"]',
            ]

            for selector in share_selectors:
                try:
                    btn = self.page.locator(selector).first
                    if btn.count() > 0 and btn.is_visible(timeout=2000):
                        btn.click()
                        time.sleep(2)
                        break
                except:
                    continue

            # 공유 링크 추출 (URL 복사 또는 입력창에서)
            url_selectors = [
                'input[readonly][value*="naver.me"]',
                'input[readonly][value*="map.naver"]',
                'input[value*="http"]',
                '.share_url input',
                'input.url_text',
            ]

            for selector in url_selectors:
                try:
                    inp = self.page.locator(selector).first
                    if inp.count() > 0:
                        url = inp.get_attribute('value')
                        if url and ('naver' in url or 'http' in url):
                            print(f"OK ({url[:40]}...)")
                            # 공유 다이얼로그 닫기
                            self.page.keyboard.press('Escape')
                            time.sleep(0.5)
                            return url
                except:
                    continue

            # URL 클립보드 복사 버튼 시도
            copy_selectors = [
                'button:has-text("복사")',
                'button:has-text("URL 복사")',
                '.btn_copy',
            ]

            for selector in copy_selectors:
                try:
                    btn = self.page.locator(selector).first
                    if btn.count() > 0 and btn.is_visible(timeout=1000):
                        # 클립보드 접근이 어려우므로 URL 필드 재확인
                        break
                except:
                    continue

            # 현재 URL에서 추출 시도
            current_url = self.page.url
            if 'map.naver.com' in current_url and '/my-place/' in current_url:
                print(f"OK (페이지 URL)")
                return current_url

            print("실패")
            return None

        except Exception as e:
            print(f"오류: {str(e)[:30]}")
            return None


def main():
    """테스트"""
    print("NaverMapSaver 모듈")
    print("사용법: NaverMapSaver(page, folder_name).save_addresses(address_list)")


if __name__ == '__main__':
    main()
