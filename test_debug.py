#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
save-widget HTML 구조 디버그 - 장소 상세 페이지 직접 이동
"""

import time
from urllib.parse import quote
from playwright.sync_api import sync_playwright

from modules.naver_login import NaverLogin


def debug_save_widget():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            channel='chrome',
            slow_mo=100,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-infobars',
            ]
        )

        context = browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )

        page = context.new_page()

        # 로그인
        print("=" * 60)
        print("save-widget 디버그 (장소 상세)")
        print("=" * 60)

        login_module = NaverLogin()
        if not login_module.login(page, context):
            print("[오류] 로그인 실패")
            browser.close()
            return

        # 검색 후 첫 번째 결과 클릭하는 방식으로 진행
        test_address = "서울특별시 중랑구 신내로 16"
        encoded = quote(test_address)
        url = f"https://map.naver.com/p/search/{encoded}"

        print(f"\n[1] 검색 URL 이동...")
        page.goto(url, wait_until='networkidle', timeout=30000)
        time.sleep(3)

        # 첫 번째 검색 결과 클릭 (list iframe에서)
        print("\n[2] 검색 결과 클릭...")
        for frame in page.frames:
            if 'place.naver.com/place/list' in frame.url:
                print(f"  -> list frame 발견")
                # 첫 번째 장소 링크 클릭
                links = frame.locator('a[href*="/place/"]').all()
                print(f"  -> 링크 개수: {len(links)}")
                if links:
                    links[0].click()
                    time.sleep(4)
                    print("  -> 클릭 완료")
                break

        page.screenshot(path="debug_1_after_click.png")
        print("  -> debug_1_after_click.png 저장")

        # 장소 상세 frame 찾기
        print("\n[3] 장소 상세 frame 찾기...")
        place_frame = None
        for frame in page.frames:
            if 'place.naver.com/place/' in frame.url and '/list' not in frame.url:
                place_frame = frame
                print(f"  -> 발견: {frame.url[:60]}...")
                break

        if place_frame:
            # iframe 로딩 대기
            print("\n[4] iframe 로딩 대기...")
            time.sleep(3)

            # 버튼 찾기
            print("\n[5] iframe 내 버튼 확인...")
            buttons = place_frame.locator('button').all()
            print(f"  -> 버튼 개수: {len(buttons)}")

            for i, btn in enumerate(buttons):
                try:
                    text = btn.inner_text().strip().replace('\n', ' ')[:25]
                    cls = btn.get_attribute('class') or ''
                    visible = btn.is_visible()
                    if visible:
                        print(f"  [{i}] class='{cls[:40]}' text='{text}'")
                except:
                    pass

            # 저장 버튼 찾기 및 클릭
            print("\n[6] 저장 버튼 찾기...")
            save_btn = place_frame.locator('button.btn_favorite').first
            if save_btn.count() > 0:
                visible = save_btn.is_visible()
                print(f"  -> btn_favorite: visible={visible}")
                if visible:
                    save_btn.click()
                    time.sleep(3)
                    print("  -> 클릭 완료!")

                    page.screenshot(path="debug_2_after_save.png")
                    print("  -> debug_2_after_save.png 저장")

                    # save-widget 확인 (메인 페이지)
                    print("\n[7] save-widget 확인...")
                    save_widget = page.locator('.__saveWidgetWrap').first
                    if save_widget.count() > 0 and save_widget.is_visible(timeout=3000):
                        print("  -> save-widget 발견!")
                        html = save_widget.inner_html()
                        with open("debug_save_widget.html", "w", encoding="utf-8") as f:
                            f.write(html)
                        print(f"  -> debug_save_widget.html 저장 ({len(html)} bytes)")

                        # 새 리스트 찾기
                        new_list = page.locator('text="새 리스트"').all()
                        print(f"  -> '새 리스트' 요소: {len(new_list)}")
                    else:
                        print("  -> save-widget 없음!")
            else:
                print("  -> btn_favorite 없음!")
        else:
            print("  -> 장소 상세 frame 없음!")

        print("\n60초 대기...")
        time.sleep(60)

        browser.close()


if __name__ == '__main__':
    debug_save_widget()
