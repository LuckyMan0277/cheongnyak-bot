#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
청약봇 모듈 패키지

모듈 구성:
1. sh_notice_checker - SH 공고게시판 모집공고 확인
2. attachment_downloader - 첨부파일 다운로드
3. address_extractor - 주소 추출 (지번/도로명)
4. address_normalizer - 도로명 주소 통일 및 중복 제거
5. naver_login - 네이버 자동 로그인
6. naver_map_saver - 네이버 지도 저장
"""

from .sh_notice_checker import SHNoticeChecker, Notice
from .attachment_downloader import AttachmentDownloader
from .address_extractor import AddressExtractor, ExtractedAddresses
from .address_normalizer import AddressNormalizer
from .naver_login import NaverLogin
from .naver_map_saver import NaverMapSaver, SaveResult

__all__ = [
    'SHNoticeChecker',
    'Notice',
    'AttachmentDownloader',
    'AddressExtractor',
    'ExtractedAddresses',
    'AddressNormalizer',
    'NaverLogin',
    'NaverMapSaver',
    'SaveResult',
]
