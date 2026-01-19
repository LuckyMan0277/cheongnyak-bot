#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
첨부파일 다운로드 모듈

역할:
- SH/LH/GH 공고 상세 페이지에서 첨부파일(PDF, Excel, HWP) 다운로드
- 공고명 폴더에 파일 저장
"""

import re
import time
from pathlib import Path
from typing import List
from playwright.sync_api import Page, Browser


class AttachmentDownloader:
    """첨부파일 다운로드"""

    SUPPORTED_EXTENSIONS = ['.pdf', '.xlsx', '.xls', '.hwp']

    def __init__(self, data_dir: str = 'data/sh'):
        """
        Args:
            data_dir: 다운로드 기본 디렉토리
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def create_notice_dir(self, title: str) -> Path:
        """
        공고명으로 디렉토리 생성

        Args:
            title: 공고 제목

        Returns:
            생성된 디렉토리 경로
        """
        # 파일명으로 사용 불가능한 문자 제거
        safe_name = title.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
        safe_name = re.sub(r'[<>:"/\\|?*\n\r\t]', '_', safe_name)
        safe_name = re.sub(r'\s+', ' ', safe_name).strip()[:100]

        notice_dir = self.data_dir / safe_name
        notice_dir.mkdir(parents=True, exist_ok=True)
        return notice_dir

    def download_all(self, page: Page, notice_dir: Path) -> List[Path]:
        """
        상세 페이지에서 모든 첨부파일 다운로드

        Args:
            page: Playwright 페이지 (상세 페이지 상태)
            notice_dir: 저장할 디렉토리

        Returns:
            다운로드된 파일 경로 리스트
        """
        current_url = page.url

        # 사이트별 다운로드 방식 분기
        if 'i-sh.co.kr' in current_url:
            return self._download_sh(page, notice_dir)
        elif 'lh.or.kr' in current_url:
            return self._download_lh(page, notice_dir)
        elif 'gh.or.kr' in current_url:
            return self._download_gh(page, notice_dir)
        else:
            print(f"  [AttachmentDownloader] 지원하지 않는 사이트: {current_url}")
            return []

    def _download_sh(self, page: Page, notice_dir: Path) -> List[Path]:
        """SH 사이트 첨부파일 다운로드"""
        downloaded_files = []

        try:
            # SH 사이트는 onclick="existFile('N')" 형식의 링크 사용
            attachment_links = page.locator('a[onclick*="existFile"]').all()
            print(f"  [AttachmentDownloader] SH 첨부파일: {len(attachment_links)}개")

            for idx, link in enumerate(attachment_links, 1):
                try:
                    filename = link.inner_text().strip()

                    if not self._is_supported_file(filename):
                        continue

                    print(f"    [{idx}] {filename[:50]}...", end=' ')

                    with page.expect_download(timeout=15000) as download_info:
                        link.click()

                    download = download_info.value
                    save_path = notice_dir / self._safe_filename(filename)
                    download.save_as(str(save_path))
                    downloaded_files.append(save_path)
                    print("OK")

                    time.sleep(0.5)

                except Exception as e:
                    print(f"FAIL ({e})")
                    continue

        except Exception as e:
            print(f"  [AttachmentDownloader] SH 오류: {e}")

        return downloaded_files

    def _download_lh(self, page: Page, notice_dir: Path) -> List[Path]:
        """LH 사이트 첨부파일 다운로드"""
        downloaded_files = []

        try:
            # LH 사이트는 href="javascript:fileDownLoad('파일ID')" 형식
            attachment_links = page.locator('a[href*="fileDownLoad"]').all()
            print(f"  [AttachmentDownloader] LH 첨부파일: {len(attachment_links)}개")

            for idx, link in enumerate(attachment_links, 1):
                try:
                    filename = link.inner_text().strip()

                    if not self._is_supported_file(filename):
                        continue

                    print(f"    [{idx}] {filename[:50]}...", end=' ')

                    with page.expect_download(timeout=30000) as download_info:
                        link.click()

                    download = download_info.value
                    # LH는 다운로드된 파일명 사용 (서버에서 제공하는 파일명)
                    suggested_filename = download.suggested_filename or filename
                    save_path = notice_dir / self._safe_filename(suggested_filename)
                    download.save_as(str(save_path))
                    downloaded_files.append(save_path)
                    print("OK")

                    time.sleep(0.5)

                except Exception as e:
                    print(f"FAIL ({e})")
                    continue

        except Exception as e:
            print(f"  [AttachmentDownloader] LH 오류: {e}")

        return downloaded_files

    def _download_gh(self, page: Page, notice_dir: Path) -> List[Path]:
        """GH 사이트 첨부파일 다운로드"""
        downloaded_files = []

        try:
            # GH 사이트는 href="?mode=download&articleNo=...&attachNo=..." 형식
            attachment_links = page.locator('a[href*="mode=download"]').all()
            print(f"  [AttachmentDownloader] GH 첨부파일: {len(attachment_links)}개")

            for idx, link in enumerate(attachment_links, 1):
                try:
                    # GH는 링크 텍스트가 "다운로드"이고, title 속성에 파일명이 있음
                    title_attr = link.get_attribute('title') or ''
                    filename = title_attr.replace(' 다운로드', '').strip()
                    if not filename:
                        filename = link.inner_text().strip()
                    if not filename:
                        filename = f'file_{idx}'

                    if not self._is_supported_file(filename):
                        continue

                    print(f"    [{idx}] {filename[:50]}...", end=' ')

                    with page.expect_download(timeout=30000) as download_info:
                        link.click()

                    download = download_info.value
                    suggested_filename = download.suggested_filename or filename
                    save_path = notice_dir / self._safe_filename(suggested_filename)
                    download.save_as(str(save_path))
                    downloaded_files.append(save_path)
                    print("OK")

                    time.sleep(0.5)

                except Exception as e:
                    print(f"FAIL ({e})")
                    continue

        except Exception as e:
            print(f"  [AttachmentDownloader] GH 오류: {e}")

        return downloaded_files

    def _is_supported_file(self, filename: str) -> bool:
        """지원되는 파일 확장자인지 확인"""
        return any(ext in filename.lower() for ext in self.SUPPORTED_EXTENSIONS)

    def _safe_filename(self, filename: str) -> str:
        """파일명에서 사용 불가능한 문자 제거"""
        safe = re.sub(r'[<>:"/\\|?*]', '_', filename)
        return safe.strip()


def main():
    """테스트"""
    from playwright.sync_api import sync_playwright

    downloader = AttachmentDownloader()
    print(f"다운로드 디렉토리: {downloader.data_dir}")


if __name__ == '__main__':
    main()
