"""
상담 챗봇 오케스트레이터

분석 → 답변 생성 → 피드백 검증의 파이프라인을 관리합니다.
피드백 불통과 시 최대 N회까지 답변을 재생성합니다.
"""

from dataclasses import dataclass, field
from anthropic import Anthropic

from .agents import AnalysisAgent, ResponseAgent, FeedbackAgent, AnalysisResult, FeedbackResult


@dataclass
class TurnResult:
    """한 턴의 결과"""
    user_input: str
    analysis: AnalysisResult
    response: str
    feedback: FeedbackResult
    retry_count: int


class CounselingChatbot:
    """상담 챗봇 메인 클래스"""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-sonnet-4-20250514",
        max_retries: int = 2,
        verbose: bool = False,
    ):
        """
        Args:
            api_key: Anthropic API 키 (없으면 ANTHROPIC_API_KEY 환경변수 사용)
            model: 사용할 모델
            max_retries: 피드백 불통과 시 최대 재시도 횟수
            verbose: 상세 로그 출력 여부
        """
        self.client = Anthropic(api_key=api_key)
        self.max_retries = max_retries
        self.verbose = verbose

        self.analysis_agent = AnalysisAgent(self.client, model)
        self.response_agent = ResponseAgent(self.client, model)
        self.feedback_agent = FeedbackAgent(self.client, model)

        self.conversation_history: list[dict] = []

    def chat(self, user_input: str) -> str:
        """
        사용자 입력을 받아 상담 답변을 반환합니다.

        파이프라인:
        1. 분석 에이전트가 입력을 상담학적으로 분석
        2. 답변 에이전트가 분석 기반으로 답변 생성
        3. 피드백 에이전트가 답변 검증
        4. 불통과 시 피드백을 포함하여 답변 재생성 (최대 max_retries회)
        """
        if self.verbose:
            print(f"\n{'='*60}")
            print(f"[내담자] {user_input}")
            print(f"{'='*60}")

        # 1단계: 분석
        if self.verbose:
            print("\n[1] 분석 에이전트 실행 중...")

        analysis = self.analysis_agent.analyze(user_input, self.conversation_history)

        if self.verbose:
            print(f"  감정: {', '.join(analysis.emotions)}")
            print(f"  핵심 욕구: {', '.join(analysis.core_needs)}")
            print(f"  상담 맥락: {analysis.counseling_context}")

        # 2단계: 답변 생성
        if self.verbose:
            print("\n[2] 답변 에이전트 실행 중...")

        response_text = self.response_agent.generate(
            analysis, self.conversation_history
        )

        # 3단계: 피드백 루프
        feedback = None
        retry_count = 0

        for attempt in range(self.max_retries + 1):
            if self.verbose:
                print(f"\n[3] 피드백 에이전트 실행 중... (시도 {attempt + 1})")

            feedback = self.feedback_agent.evaluate(
                user_input, analysis, response_text, self.conversation_history
            )

            if self.verbose:
                print(f"  점수: {feedback.score}/10")
                print(f"  통과: {'O' if feedback.passed else 'X'}")
                if feedback.issues:
                    print(f"  이슈: {', '.join(feedback.issues)}")

            if feedback.passed:
                break

            # 불통과 → 재생성
            retry_count += 1
            if attempt < self.max_retries:
                if self.verbose:
                    print(f"\n[2] 답변 재생성 중... (피드백 반영)")

                response_text = self.response_agent.generate(
                    analysis,
                    self.conversation_history,
                    feedback=feedback.feedback,
                    previous_response=response_text,
                )

        # 대화 이력 업데이트
        self.conversation_history.append({"role": "user", "content": user_input})
        self.conversation_history.append({"role": "assistant", "content": response_text})

        if self.verbose:
            print(f"\n[완료] 재시도 횟수: {retry_count}")
            print(f"{'='*60}")

        return response_text

    def reset(self):
        """대화 이력 초기화"""
        self.conversation_history.clear()

    def get_history(self) -> list[dict]:
        """대화 이력 반환"""
        return list(self.conversation_history)
