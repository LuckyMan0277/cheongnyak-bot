#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""내 장소 페이지 구조 확인용 테스트"""

import time
from playwright.sync_api import sync_playwright
from modules.naver_login import NaverLogin


def main():
    print("내 장소 페이지 HTML 저장 테스트")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            channel='chrome',
            slow_mo=100,
        )

        context = browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )

        page = context.new_page()

        # 네이버 로그인
        login = NaverLogin()
        if not login.login(page, context):
            print("로그인 실패")
            browser.close()
            return

        print("\n로그인 성공, 네이버 지도로 이동...")

        # 먼저 네이버 지도 메인으로 이동
        page.goto("https://map.naver.com/p/", wait_until='domcontentloaded', timeout=20000)
        time.sleep(3)

        # "저장" 버튼 클릭 (내 장소 메뉴)
        print("'저장' 버튼 찾는 중...")
        save_selectors = [
            'button.btn_navbar:has-text("저장")',
            'button:has(span.navbar_text:has-text("저장"))',
            '.navbar_text:has-text("저장")',
        ]

        for selector in save_selectors:
            try:
                btn = page.locator(selector).first
                if btn.count() > 0 and btn.is_visible(timeout=2000):
                    print(f"  저장 버튼 발견: {selector}")
                    btn.click()
                    time.sleep(5)  # 사이드바 로딩 대기
                    break
            except Exception as e:
                print(f"  {selector}: {e}")

        # 현재 URL 출력
        print(f"현재 URL: {page.url}")

        # HTML 저장 (사이드바 포함)
        html = page.content()
        with open("debug_my_place.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("debug_my_place.html 저장됨")

        # iframe 내용도 저장
        iframes = page.locator('iframe').all()
        print(f"발견된 iframe: {len(iframes)}개")
        for i, iframe in enumerate(iframes):
            try:
                src = iframe.get_attribute('src') or ''
                print(f"  iframe[{i}]: {src[:80]}...")
                frame = iframe.content_frame()
                if frame:
                    frame_html = frame.content()
                    with open(f"debug_iframe_{i}.html", "w", encoding="utf-8") as f:
                        f.write(frame_html)
                    print(f"    debug_iframe_{i}.html 저장됨")
            except Exception as e:
                print(f"    오류: {e}")

        # 30초 대기 (브라우저 확인용)
        print("\n브라우저에서 내 장소 페이지를 직접 확인하세요.")
        print("30초 후 종료...")
        time.sleep(30)

        browser.close()


if __name__ == '__main__':
    main()
