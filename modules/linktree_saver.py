#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linktree 자동화 모듈

역할:
- Linktree에 새 링크 추가
- Google 로그인 지원 (수동 로그인 후 쿠키 저장)
"""

import json
import time
from pathlib import Path
from typing import Optional
from playwright.sync_api import Page, BrowserContext, sync_playwright
from dataclasses import dataclass


@dataclass
class LinkTreeResult:
    """링크 추가 결과"""
    success: bool
    link_title: str
    link_url: str
    error: Optional[str] = None


class LinktreeSaver:
    """Linktree 링크 추가 자동화"""

    def __init__(self, cookies_file: str = 'linktree_cookies.json'):
        """
        Args:
            cookies_file: 쿠키 저장 파일 경로
        """
        self.cookies_file = Path(cookies_file)

    def add_link(self, page: Page, context: BrowserContext, title: str, url: str) -> LinkTreeResult:
        """
        Linktree에 새 링크 추가

        Args:
            page: Playwright 페이지
            context: 브라우저 컨텍스트
            title: 링크 제목
            url: 링크 URL

        Returns:
            LinkTreeResult
        """
        try:
            # 로그인 확인 및 수행
            if not self._ensure_logged_in(page, context):
                return LinkTreeResult(success=False, link_title=title, link_url=url, error="로그인 실패")

            # 관리 페이지로 이동
            page.goto("https://linktr.ee/admin", wait_until='domcontentloaded', timeout=20000)
            time.sleep(3)

            # 링크 추가 버튼 클릭
            if not self._click_add_link_button(page):
                return LinkTreeResult(success=False, link_title=title, link_url=url, error="링크 추가 버튼 없음")

            time.sleep(2)

            # URL 입력
            if not self._enter_url(page, url):
                return LinkTreeResult(success=False, link_title=title, link_url=url, error="URL 입력 실패")

            time.sleep(1)

            # 제목 입력
            if not self._enter_title(page, title):
                return LinkTreeResult(success=False, link_title=title, link_url=url, error="제목 입력 실패")

            time.sleep(1)

            # 저장
            if not self._save_link(page):
                return LinkTreeResult(success=False, link_title=title, link_url=url, error="저장 실패")

            # 쿠키 저장
            self._save_cookies(context)

            return LinkTreeResult(success=True, link_title=title, link_url=url)

        except Exception as e:
            return LinkTreeResult(success=False, link_title=title, link_url=url, error=str(e))

    def _ensure_logged_in(self, page: Page, context: BrowserContext) -> bool:
        """로그인 확인 및 수행"""
        # 쿠키 로드 시도
        self._load_cookies(context)

        # Linktree 관리 페이지로 이동
        page.goto("https://linktr.ee/admin", wait_until='domcontentloaded', timeout=20000)
        time.sleep(3)

        # 로그인 상태 확인
        if self._is_logged_in(page):
            print("[Linktree] 이미 로그인됨")
            return True

        # 수동 로그인 필요
        return self._manual_login(page, context)

    def _is_logged_in(self, page: Page) -> bool:
        """로그인 상태 확인"""
        current_url = page.url

        # 관리 페이지에 있으면 로그인된 상태
        if '/admin' in current_url and 'login' not in current_url:
            return True

        # 로그인 페이지로 리다이렉트되면 로그인 안 된 상태
        if 'login' in current_url or 'auth' in current_url:
            return False

        # 프로필 또는 대시보드 요소 확인
        dashboard_selectors = [
            '[data-testid="ProfileHeader"]',
            '[data-testid="LinksSection"]',
            '.admin-nav',
            'button:has-text("Add link")',
            'button:has-text("링크 추가")',
        ]

        for selector in dashboard_selectors:
            try:
                if page.locator(selector).count() > 0:
                    return True
            except:
                continue

        return False

    def _manual_login(self, page: Page, context: BrowserContext) -> bool:
        """수동 로그인 (Google 로그인 지원)"""
        print("\n" + "=" * 60)
        print("Linktree 로그인이 필요합니다.")
        print("브라우저에서 Google 로그인을 완료해주세요.")
        print("=" * 60 + "\n")

        # 로그인 페이지로 이동
        page.goto("https://linktr.ee/login", wait_until='domcontentloaded')
        time.sleep(2)

        # Google 로그인 버튼 클릭 시도
        google_selectors = [
            'button:has-text("Continue with Google")',
            'button:has-text("Google")',
            '[data-testid="GoogleButton"]',
            'a[href*="google"]',
        ]

        for selector in google_selectors:
            try:
                btn = page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=2000):
                    print("[Linktree] Google 로그인 버튼 클릭...")
                    btn.click()
                    time.sleep(2)
                    break
            except:
                continue

        # 60초 대기 (Google 로그인 완료 대기)
        print("60초 동안 로그인을 완료해주세요...")
        for i in range(60):
            time.sleep(1)
            if self._is_logged_in(page):
                print("[Linktree] 로그인 성공!")
                self._save_cookies(context)
                return True
            # 진행 표시
            if i % 10 == 0:
                print(f"  {60 - i}초 남음...")

        # 최종 확인
        if self._is_logged_in(page):
            print("[Linktree] 로그인 성공!")
            self._save_cookies(context)
            return True

        print("[Linktree] 로그인 타임아웃")
        return False

    def _click_add_link_button(self, page: Page) -> bool:
        """링크 추가 버튼 클릭"""
        add_selectors = [
            'button:has-text("Add link")',
            'button:has-text("링크 추가")',
            '[data-testid="AddLinkButton"]',
            'button[class*="add"]',
        ]

        for selector in add_selectors:
            try:
                btn = page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=3000):
                    btn.click()
                    return True
            except:
                continue

        return False

    def _enter_url(self, page: Page, url: str) -> bool:
        """URL 입력"""
        url_selectors = [
            'input[placeholder*="URL"]',
            'input[placeholder*="url"]',
            'input[name="url"]',
            'input[type="url"]',
            '[data-testid="LinkUrlInput"]',
            'input[placeholder*="Enter URL"]',
        ]

        for selector in url_selectors:
            try:
                inp = page.locator(selector).first
                if inp.count() > 0 and inp.is_visible(timeout=2000):
                    inp.click()
                    time.sleep(0.2)
                    inp.fill(url)
                    return True
            except:
                continue

        return False

    def _enter_title(self, page: Page, title: str) -> bool:
        """제목 입력"""
        # Linktree는 제목 필드가 URL 입력 후 나타남
        title_selectors = [
            'input[placeholder*="Title"]',
            'input[placeholder*="제목"]',
            'input[name="title"]',
            '[data-testid="LinkTitleInput"]',
            'input[placeholder*="Enter title"]',
        ]

        for selector in title_selectors:
            try:
                inp = page.locator(selector).first
                if inp.count() > 0 and inp.is_visible(timeout=2000):
                    inp.click()
                    time.sleep(0.2)
                    inp.fill(title)
                    return True
            except:
                continue

        return False

    def _save_link(self, page: Page) -> bool:
        """링크 저장 (Add/Save 버튼 클릭)"""
        save_selectors = [
            'button:has-text("Add")',
            'button:has-text("Save")',
            'button:has-text("저장")',
            'button:has-text("추가")',
            'button[type="submit"]',
            '[data-testid="SaveButton"]',
        ]

        for selector in save_selectors:
            try:
                btn = page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=2000):
                    btn.click()
                    time.sleep(2)
                    return True
            except:
                continue

        # 엔터키로 저장 시도
        try:
            page.keyboard.press('Enter')
            time.sleep(2)
            return True
        except:
            pass

        return False

    def _save_cookies(self, context: BrowserContext):
        """쿠키 저장"""
        try:
            cookies = context.cookies()
            with open(self.cookies_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
            print("[Linktree] 쿠키 저장됨")
        except Exception as e:
            print(f"[Linktree] 쿠키 저장 실패: {e}")

    def _load_cookies(self, context: BrowserContext) -> bool:
        """쿠키 로드"""
        try:
            if self.cookies_file.exists():
                with open(self.cookies_file, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                context.add_cookies(cookies)
                print("[Linktree] 쿠키 로드됨")
                return True
        except Exception as e:
            print(f"[Linktree] 쿠키 로드 실패: {e}")
        return False


def main():
    """테스트"""
    print("LinktreeSaver 모듈")
    print("사용법:")
    print("  saver = LinktreeSaver()")
    print("  result = saver.add_link(page, context, '제목', 'https://example.com')")


if __name__ == '__main__':
    main()
