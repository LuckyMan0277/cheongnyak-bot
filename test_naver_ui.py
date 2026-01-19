#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 지도 폴더 저장 테스트
"""

import time
from playwright.sync_api import sync_playwright

from modules.naver_login import NaverLogin
from modules.naver_map_saver import NaverMapSaver


def test_naver_save():
    with sync_playwright() as p:
        # 실제 Chrome 브라우저 사용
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
        print("네이버 지도 폴더 저장 테스트")
        print("=" * 60)

        login_module = NaverLogin()
        if not login_module.login(page, context):
            print("[오류] 로그인 실패")
            browser.close()
            return

        # 테스트할 주소 목록
        test_addresses = [
            "서울특별시 중랑구 신내로 16",
            "서울특별시 중랑구 용마산로 596",
        ]

        test_folder = "테스트폴더_삭제해주세요"

        print(f"\n테스트 폴더명: {test_folder}")
        print(f"테스트 주소: {len(test_addresses)}개")
        print("-" * 60)

        # NaverMapSaver로 저장
        saver = NaverMapSaver(page, folder_name=test_folder)
        result = saver.save_addresses(test_addresses)

        print("\n" + "=" * 60)
        print(f"[결과] 총: {result.total}, 성공: {result.success}, 실패: {result.fail}")
        if result.failed_addresses:
            print(f"실패한 주소:")
            for addr in result.failed_addresses:
                print(f"  - {addr}")
        print("=" * 60)

        print("\n10초 후 브라우저 종료...")
        time.sleep(10)

        browser.close()


if __name__ == '__main__':
    test_naver_save()
