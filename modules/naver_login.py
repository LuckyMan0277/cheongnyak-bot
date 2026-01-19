#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 자동 로그인 모듈

역할:
- .env의 NAVER_ID, NAVER_PASSWORD로 자동 로그인
- 쿠키 저장/로드로 세션 유지
- 로그인 상태 확인
"""

import os
import json
import time
from pathlib import Path
from typing import Optional
from playwright.sync_api import Page, BrowserContext
from dotenv import load_dotenv

# 프로젝트 루트의 .env 파일 로드
project_root = Path(__file__).parent.parent
load_dotenv(project_root / '.env')


class NaverLogin:
    """네이버 자동 로그인"""

    def __init__(self, cookies_file: str = 'naver_cookies.json'):
        """
        Args:
            cookies_file: 쿠키 저장 파일 경로
        """
        self.cookies_file = Path(cookies_file)
        self.naver_id = os.getenv('NAVER_ID', '').strip()
        self.naver_password = os.getenv('NAVER_PASSWORD', '').strip()

    def login(self, page: Page, context: BrowserContext) -> bool:
        """
        네이버 로그인 (자동 또는 수동)

        Args:
            page: Playwright 페이지
            context: 브라우저 컨텍스트

        Returns:
            로그인 성공 여부
        """
        # 1. 먼저 현재 로그인 상태 확인 (쿠키 로드 없이)
        print("[NaverLogin] 로그인 상태 확인 중...")
        if self.check_login(page):
            print("[NaverLogin] 이미 로그인되어 있음")
            return True

        # 2. 쿠키로 로그인 시도
        if self._load_cookies(context):
            if self.check_login(page):
                print("[NaverLogin] 쿠키로 로그인 유지됨")
                return True
            print("[NaverLogin] 쿠키가 만료됨, 재로그인 필요")

        # 3. 자동 로그인 시도
        if self.naver_id and self.naver_password:
            if self._auto_login(page, context):
                return True

        # 4. 수동 로그인
        return self._manual_login(page, context)

    def check_login(self, page: Page, debug: bool = False) -> bool:
        """
        로그인 상태 확인

        Args:
            page: Playwright 페이지
            debug: 디버그 모드 (HTML 저장)

        Returns:
            로그인 여부
        """
        try:
            page.goto("https://www.naver.com", wait_until='networkidle', timeout=15000)
            time.sleep(2)

            # 디버그: HTML 저장
            if debug:
                html = page.content()
                with open("debug_naver.html", "w", encoding="utf-8") as f:
                    f.write(html)
                print("[NaverLogin] debug_naver.html 저장됨")

            # 방법 1: NID_SES 쿠키 기반 확인 (가장 신뢰할 수 있음)
            cookies = page.context.cookies()
            nid_ses = next((c for c in cookies if c['name'] == 'NID_SES'), None)
            if nid_ses:
                # NID_SES 쿠키가 있으면 로그인된 상태일 가능성 높음
                # 추가로 페이지에서 로그아웃 버튼이 있는지 확인
                pass

            # 방법 2: 로그인/로그아웃 링크 텍스트로 확인
            page_text = page.inner_text('body')

            # "로그아웃" 텍스트가 있으면 로그인된 상태
            if '로그아웃' in page_text:
                if debug:
                    print("[NaverLogin] '로그아웃' 텍스트 발견 -> 로그인됨")
                return True

            # "로그인" 텍스트가 우측 상단 영역에 있는지 확인
            # 네이버 메인의 우측 상단 MyView 영역
            try:
                my_view = page.locator('#MyView, .MyView, [class*="MyView"]').first
                if my_view.count() > 0:
                    my_view_text = my_view.inner_text()
                    if debug:
                        print(f"[NaverLogin] MyView 텍스트: {my_view_text[:100]}")
                    if '로그인' in my_view_text:
                        return False
                    if '로그아웃' in my_view_text or '내정보' in my_view_text:
                        return True
            except:
                pass

            # 방법 3: 프로필 이미지 확인 (다양한 선택자)
            profile_selectors = [
                'img[alt*="프로필"]',
                'img[class*="profile"]',
                'img[class*="Profile"]',
                '.MyView img',
                '[class*="MyView"] img[src*="phinf.pstatic.net"]',
            ]
            for sel in profile_selectors:
                if page.locator(sel).count() > 0:
                    if debug:
                        print(f"[NaverLogin] 프로필 이미지 발견: {sel}")
                    return True

            # 방법 4: 로그인 링크 확인
            login_selectors = [
                'a[href*="nid.naver.com/nidlogin"]',
                'a:has-text("로그인")',
            ]
            for sel in login_selectors:
                try:
                    if page.locator(sel).count() > 0:
                        if debug:
                            print(f"[NaverLogin] 로그인 링크 발견: {sel}")
                        return False
                except:
                    pass

            if debug:
                print("[NaverLogin] 확인 불가, 기본값 False")
            return False
        except Exception as e:
            print(f"[NaverLogin] 로그인 상태 확인 오류: {e}")
            return False

    def save_cookies(self, context: BrowserContext):
        """쿠키 저장"""
        try:
            cookies = context.cookies()
            with open(self.cookies_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
            print("[NaverLogin] 쿠키 저장됨")
        except Exception as e:
            print(f"[NaverLogin] 쿠키 저장 실패: {e}")

    def _load_cookies(self, context: BrowserContext) -> bool:
        """쿠키 로드"""
        try:
            if self.cookies_file.exists():
                with open(self.cookies_file, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                context.add_cookies(cookies)
                print("[NaverLogin] 쿠키 로드됨")
                return True
        except Exception as e:
            print(f"[NaverLogin] 쿠키 로드 실패: {e}")
        return False

    def _auto_login(self, page: Page, context: BrowserContext) -> bool:
        """자동 로그인"""
        try:
            print("[NaverLogin] 자동 로그인 시도...")
            page.goto("https://nid.naver.com/nidlogin.login", wait_until='domcontentloaded')
            time.sleep(2)

            # 아이디 입력
            id_input = page.locator('#id')
            if id_input.count() == 0:
                print("[NaverLogin] 아이디 입력란 없음")
                return False

            id_input.fill(self.naver_id)
            time.sleep(0.5)

            # 비밀번호 입력
            pw_input = page.locator('#pw')
            if pw_input.count() == 0:
                print("[NaverLogin] 비밀번호 입력란 없음")
                return False

            pw_input.fill(self.naver_password)
            time.sleep(0.5)

            # 로그인 버튼 클릭
            login_btn = page.locator('button[type="submit"]')
            if login_btn.count() == 0:
                print("[NaverLogin] 로그인 버튼 없음")
                return False

            login_btn.click()
            print("[NaverLogin] 로그인 버튼 클릭, 대기 중...")
            time.sleep(3)

            # 로그인 확인 (10초 대기)
            for i in range(10):
                time.sleep(1)
                current_url = page.url

                # 로그인 페이지를 벗어났는지 확인
                if 'nid.naver.com/nidlogin' not in current_url:
                    print("[NaverLogin] 자동 로그인 성공!")
                    time.sleep(2)
                    self.save_cookies(context)
                    return True

                # 에러 메시지 확인
                error_msg = page.locator('.error_msg, .error')
                if error_msg.count() > 0:
                    try:
                        error_text = error_msg.first.text_content()
                        if error_text and error_text.strip():
                            print(f"[NaverLogin] 로그인 오류: {error_text}")
                            return False
                    except:
                        pass

            print("[NaverLogin] 자동 로그인 실패 (타임아웃)")
            return False

        except Exception as e:
            print(f"[NaverLogin] 자동 로그인 오류: {e}")
            return False

    def _manual_login(self, page: Page, context: BrowserContext) -> bool:
        """수동 로그인 대기"""
        print("\n" + "=" * 60)
        print("네이버 로그인이 필요합니다.")
        print("브라우저에서 로그인을 완료해주세요.")
        print("'로그인 상태 유지'를 체크하세요!")
        print("=" * 60 + "\n")

        # 로그인 페이지로 이동
        page.goto("https://nid.naver.com/nidlogin.login")

        print("30초 대기합니다...")
        time.sleep(30)

        # 로그인 확인
        if self.check_login(page):
            print("[NaverLogin] 수동 로그인 성공!")
            self.save_cookies(context)
            return True
        else:
            print("[NaverLogin] 로그인 확인 불가, 계속 진행")
            self.save_cookies(context)
            return True


def main():
    """테스트"""
    login_module = NaverLogin()

    print("NaverLogin 모듈 초기화 완료")
    print(f"  NAVER_ID 설정: {'O' if login_module.naver_id else 'X'}")
    print(f"  NAVER_PASSWORD 설정: {'O' if login_module.naver_password else 'X'}")
    print(f"  쿠키 파일: {login_module.cookies_file}")


if __name__ == '__main__':
    main()
