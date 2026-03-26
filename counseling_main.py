#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
상담 챗봇 실행 스크립트

사용법:
    python counseling_main.py                  # 기본 실행
    python counseling_main.py --verbose        # 에이전트 파이프라인 상세 로그
    python counseling_main.py --model claude-sonnet-4-20250514  # 모델 지정
    python counseling_main.py --max-retries 3  # 피드백 재시도 횟수
"""

import argparse
import sys

from dotenv import load_dotenv

from counseling import CounselingChatbot


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(description="상담 챗봇 - 멀티 에이전트 상담 시스템")
    parser.add_argument("--model", default="claude-sonnet-4-20250514", help="사용할 Claude 모델")
    parser.add_argument("--max-retries", type=int, default=2, help="피드백 불통과 시 최대 재시도 횟수")
    parser.add_argument("--verbose", action="store_true", help="에이전트 파이프라인 상세 로그 출력")
    args = parser.parse_args()

    chatbot = CounselingChatbot(
        model=args.model,
        max_retries=args.max_retries,
        verbose=args.verbose,
    )

    print("=" * 60)
    print("  상담 챗봇에 오신 것을 환영합니다")
    print("  편하게 이야기해 주세요. (종료: quit 또는 Ctrl+C)")
    print("=" * 60)
    print()

    while True:
        try:
            user_input = input("나: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n상담을 종료합니다. 오늘도 수고하셨습니다.")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "종료", "q"):
            print("\n상담을 종료합니다. 오늘도 수고하셨습니다.")
            break

        if user_input == "/reset":
            chatbot.reset()
            print("[대화 이력이 초기화되었습니다]\n")
            continue

        response = chatbot.chat(user_input)
        print(f"\n상담사: {response}\n")


if __name__ == "__main__":
    main()
