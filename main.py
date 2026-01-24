#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
청약봇 메인 실행 스크립트

전체 흐름:
1. SH 공고게시판에서 모집공고 확인
2. 각 공고의 첨부파일 다운로드
3. 파일에서 주소 추출
4. 도로명 주소로 통일 및 중복 제거
5. 네이버 지도에 공고명 폴더로 저장
"""

import argparse
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

# 모듈 임포트
from modules.sh_notice_checker import SHNoticeChecker
from modules.attachment_downloader import AttachmentDownloader
from modules.address_extractor import AddressExtractor
from modules.address_normalizer import AddressNormalizer
from modules.naver_login import NaverLogin
from modules.naver_map_saver import NaverMapSaver
from modules.linktree_saver import LinktreeSaver
from modules.map_visualizer import MapVisualizer


class CheongYakBot:
    """청약봇 메인 클래스"""

    def __init__(self, max_pages: int = 3, headless_crawl: bool = True, headless_save: bool = False, add_to_linktree: bool = False, visualize: bool = False):
        """
        Args:
            max_pages: 크롤링할 최대 페이지 수
            headless_crawl: 크롤링 시 headless 모드
            headless_save: 네이버 저장 시 headless 모드
            add_to_linktree: Linktree에 폴더 링크 추가 여부
            visualize: 네이버 지도 시각화 HTML 생성 여부
        """
        self.max_pages = max_pages
        self.headless_crawl = headless_crawl
        self.headless_save = headless_save
        self.add_to_linktree = add_to_linktree
        self.visualize = visualize

        # 모듈 초기화
        self.sh_checker = SHNoticeChecker(max_pages=max_pages)
        self.downloader = AttachmentDownloader()
        self.extractor = AddressExtractor()
        self.normalizer = AddressNormalizer()
        self.login_module = NaverLogin()
        self.linktree_saver = LinktreeSaver()
        self.map_visualizer = MapVisualizer()

        # 통계
        self.processed_notices = 0
        self.total_addresses_saved = 0
        self.linktree_links_added = 0
        self.visualizations_created = 0

    def run(self):
        """메인 실행"""
        print("=" * 70)
        print("청약봇 - SH 모집공고 크롤링 + 네이버 지도 저장")
        print("=" * 70)
        print(f"  - 크롤링 대상: SH")
        print(f"  - 크롤링 페이지: 1~{self.max_pages}")
        print(f"  - 크롤링 모드: {'headless' if self.headless_crawl else 'visible'}")
        print(f"  - 저장 모드: {'headless' if self.headless_save else 'visible'}")
        print(f"  - Linktree 연동: {'O' if self.add_to_linktree else 'X'}")
        print(f"  - 지도 시각화: {'O' if self.visualize else 'X'}")
        print("=" * 70)
        print()

        # 1단계: 모집공고 수집 및 처리
        notices_data = self._crawl_and_process()

        if not notices_data:
            print("\n[완료] 처리할 새 공고가 없습니다.")
            return

        # 2단계: 지도 시각화 HTML 생성 (옵션)
        if self.visualize:
            self._create_visualizations(notices_data)

        # 3단계: 네이버 지도에 저장
        self._save_to_naver(notices_data)

        # 최종 결과
        print()
        print("=" * 70)
        print("처리 완료!")
        print(f"  - 처리된 공고: {self.processed_notices}개")
        print(f"  - 저장된 주소: {self.total_addresses_saved}개")
        if self.visualize:
            print(f"  - 시각화 생성: {self.visualizations_created}개")
        if self.add_to_linktree:
            print(f"  - Linktree 추가: {self.linktree_links_added}개")
        print("=" * 70)

    def _crawl_and_process(self):
        """공고 크롤링 및 주소 처리"""
        notices_data = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.headless_crawl)
            page = browser.new_page()

            try:
                # SH 공고 수집
                print("\n[1단계] SH 모집공고 크롤링")
                print("-" * 70)
                sh_data = self._process_sh_notices(page)
                notices_data.extend(sh_data)

            except Exception as e:
                print(f"\n[오류] 크롤링 실패: {e}")
                import traceback
                traceback.print_exc()
            finally:
                browser.close()

        return notices_data

    def _create_visualizations(self, notices_data):
        """지도 시각화 HTML 파일 생성"""
        print("\n[2단계] 네이버 지도 시각화 HTML 생성")
        print("-" * 70)

        for idx, data in enumerate(notices_data, 1):
            title = data['title']
            addresses = data['addresses']
            notice_dir = data['dir']

            print(f"\n[{idx}/{len(notices_data)}] {title[:40]}...")

            html_path = self.map_visualizer.visualize_notice(
                title=title,
                addresses=addresses,
                output_dir=notice_dir
            )

            if html_path:
                self.visualizations_created += 1
                print(f"  [완료] {html_path.name}")

    def _process_sh_notices(self, page):
        """SH 공고 처리"""
        notices_data = []
        notices = self.sh_checker.collect_notices(page, skip_seen=True)
        print(f"\n새 SH 모집공고: {len(notices)}개")

        for notice in notices:
            print(f"\n[SH 처리] {notice.title[:50]}...")
            notice_dir = self.downloader.create_notice_dir(f"[SH] {notice.title}")

            page.goto(self.sh_checker.BASE_URL, wait_until='domcontentloaded')
            time.sleep(2)

            if self.sh_checker.navigate_to_detail(page, notice):
                data = self._download_and_extract(page, notice_dir, notice.title)
                if data:
                    notices_data.append(data)

            self.sh_checker.mark_as_seen(notice.title)

        return notices_data

    def _download_and_extract(self, page, notice_dir, title):
        """첨부파일 다운로드 및 주소 추출 공통 로직"""
        files = self.downloader.download_all(page, notice_dir)

        if files:
            print(f"  다운로드: {len(files)}개 파일")

            extracted = self.extractor.extract_from_files(files)
            print(f"  추출: 지번 {len(extracted.jibun_addresses)}개, 도로명 {len(extracted.road_addresses)}개")

            road_addresses = self.normalizer.normalize_to_road(
                extracted.jibun_addresses,
                extracted.road_addresses,
                extracted.full_addresses
            )

            if road_addresses:
                csv_path = notice_dir / '도로명주소.csv'
                self.normalizer.save_to_csv(road_addresses, csv_path)
                print(f"  저장: {csv_path.name}")

                return {
                    'title': title,
                    'addresses': road_addresses,
                    'dir': notice_dir
                }
            else:
                print("  [경고] 주소 없음")
        else:
            print("  [경고] 다운로드 파일 없음")

        return None

    def _save_to_naver(self, notices_data):
        """네이버 지도에 저장"""
        if not notices_data:
            return

        print("\n[4단계] 네이버 지도 저장")
        print("-" * 70)

        with sync_playwright() as p:
            # 실제 Chrome 브라우저 사용 (Chromium 자동화 감지 우회)
            browser = p.chromium.launch(
                headless=self.headless_save,
                channel='chrome',  # 시스템 Chrome 사용
                slow_mo=100,
                args=[
                    '--start-maximized',
                    '--disable-blink-features=AutomationControlled',
                    '--disable-infobars',
                    '--no-sandbox',
                ]
            )

            context = browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )

            page = context.new_page()

            try:
                # 로그인
                if not self.login_module.login(page, context):
                    print("[오류] 네이버 로그인 실패")
                    return

                # 폴더 공유 URL 수집 (Linktree용)
                folder_share_urls = []

                # 각 공고별 저장
                for idx, data in enumerate(notices_data, 1):
                    title = data['title']
                    addresses = data['addresses']

                    print(f"\n[{idx}/{len(notices_data)}] {title[:40]}...")
                    print(f"  저장할 주소: {len(addresses)}개")

                    # 네이버 지도에 저장
                    saver = NaverMapSaver(page, folder_name=title)
                    result = saver.save_addresses(addresses)

                    print(f"  [결과] 성공: {result.success}, 실패: {result.fail}")

                    self.processed_notices += 1
                    self.total_addresses_saved += result.success

                    # 폴더 공유 URL 수집
                    if result.folder_share_url:
                        folder_share_urls.append({
                            'title': title,
                            'url': result.folder_share_url
                        })

                # Linktree에 링크 추가
                if self.add_to_linktree and folder_share_urls:
                    self._add_to_linktree(page, context, folder_share_urls)

            except Exception as e:
                print(f"\n[오류] 네이버 저장 실패: {e}")
                import traceback
                traceback.print_exc()
            finally:
                browser.close()

    def _add_to_linktree(self, page, context, folder_share_urls):
        """Linktree에 폴더 링크 추가"""
        print("\n[5단계] Linktree에 링크 추가")
        print("-" * 70)

        for idx, item in enumerate(folder_share_urls, 1):
            title = item['title']
            url = item['url']

            print(f"\n[{idx}/{len(folder_share_urls)}] {title[:30]}...")

            result = self.linktree_saver.add_link(page, context, title, url)

            if result.success:
                print(f"  [Linktree] 추가 성공")
                self.linktree_links_added += 1
            else:
                print(f"  [Linktree] 추가 실패: {result.error}")

            time.sleep(2)


def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description='청약봇 - SH 모집공고 크롤링 + 네이버 지도 저장')
    parser.add_argument('--pages', type=int, default=3, help='크롤링할 페이지 수 (기본: 3)')
    parser.add_argument('--headless', action='store_true', help='네이버 저장도 headless 모드로 실행')
    parser.add_argument('--visible-crawl', action='store_true', help='크롤링도 visible 모드로 실행')
    parser.add_argument('--linktree', action='store_true', help='Linktree에 폴더 링크 자동 추가')
    parser.add_argument('--visualize', action='store_true', help='네이버 지도 시각화 HTML 생성')

    args = parser.parse_args()

    bot = CheongYakBot(
        max_pages=args.pages,
        headless_crawl=not args.visible_crawl,
        headless_save=args.headless,
        add_to_linktree=args.linktree,
        visualize=args.visualize
    )
    bot.run()


if __name__ == '__main__':
    main()
