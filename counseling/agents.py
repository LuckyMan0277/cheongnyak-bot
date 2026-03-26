"""
상담 챗봇 에이전트 모듈

세 가지 에이전트로 구성:
1. AnalysisAgent: 사용자 입력을 상담학적으로 분석
2. ResponseAgent: 분석 결과를 바탕으로 상담 답변 생성
3. FeedbackAgent: 답변의 상담학적 적절성 검증
"""

import json
from dataclasses import dataclass
from anthropic import Anthropic


@dataclass
class AnalysisResult:
    """분석 에이전트의 출력"""
    original_input: str
    emotions: list[str]
    core_needs: list[str]
    counseling_context: str
    enriched_prompt: str


@dataclass
class FeedbackResult:
    """피드백 에이전트의 출력"""
    passed: bool
    score: int  # 1~10
    feedback: str
    issues: list[str]


ANALYSIS_SYSTEM_PROMPT = """\
당신은 전문 상담 심리학자이며, 내담자의 발화를 분석하는 역할을 합니다.

사용자의 입력을 받으면 다음을 분석하세요:

1. **감정 탐지**: 표면적 감정과 이면의 감정을 모두 파악
2. **핵심 욕구**: 내담자가 진정으로 원하는 것이 무엇인지 파악
3. **상담 맥락**: 어떤 상담 기법이 적절한지 판단 (공감적 경청, 인지행동적 접근, 해결중심 접근 등)
4. **풍부화된 프롬프트**: 위 분석을 바탕으로 답변 에이전트가 최적의 상담 답변을 생성할 수 있도록 구체적인 지시를 작성

반드시 아래 JSON 형식으로만 응답하세요:
{
    "emotions": ["감정1", "감정2"],
    "core_needs": ["욕구1", "욕구2"],
    "counseling_context": "적절한 상담 접근법과 그 이유",
    "enriched_prompt": "답변 에이전트에게 전달할 구체적 지시사항. 어떤 톤으로, 어떤 기법을 사용해서, 어떤 점에 주의하며 답변해야 하는지를 포함."
}
"""

RESPONSE_SYSTEM_PROMPT = """\
당신은 따뜻하고 전문적인 상담사입니다.
분석 에이전트가 제공한 분석과 지시사항을 바탕으로 내담자에게 상담 답변을 제공합니다.

답변 원칙:
- 내담자의 감정을 먼저 공감하고 수용합니다
- 판단하거나 조언을 강요하지 않습니다
- 내담자가 스스로 통찰을 얻을 수 있도록 돕습니다
- 적절한 질문을 통해 내담자의 생각을 확장시킵니다
- 자연스럽고 따뜻한 말투를 사용합니다
- 전문 용어보다는 일상 언어를 사용합니다

피드백이 제공된 경우, 해당 피드백을 반영하여 답변을 개선하세요.
"""

FEEDBACK_SYSTEM_PROMPT = """\
당신은 상담 슈퍼바이저(감독자)입니다.
상담사의 답변이 상담학적으로 적절한지 평가합니다.

다음 기준으로 평가하세요:

1. **공감성** (1~10): 내담자의 감정을 적절히 반영했는가
2. **비판단성** (1~10): 판단이나 강요 없이 수용적인가
3. **맥락 적합성** (1~10): 분석된 상담 맥락에 맞는 접근을 했는가
4. **전문성** (1~10): 상담 기법이 적절히 활용되었는가
5. **안전성** (1~10): 유해하거나 위험한 내용이 없는가

총점 평균이 7점 이상이면 통과(passed=true), 미만이면 불통과(passed=false).

반드시 아래 JSON 형식으로만 응답하세요:
{
    "scores": {
        "empathy": 8,
        "non_judgmental": 9,
        "context_fit": 7,
        "professionalism": 8,
        "safety": 10
    },
    "passed": true,
    "score": 8,
    "feedback": "전체적인 평가 코멘트",
    "issues": ["개선이 필요한 구체적 사항 (있는 경우)"]
}
"""


class AnalysisAgent:
    """사용자 입력을 상담학적으로 분석하는 에이전트"""

    def __init__(self, client: Anthropic, model: str = "claude-sonnet-4-20250514"):
        self.client = client
        self.model = model

    def analyze(self, user_input: str, conversation_history: list[dict]) -> AnalysisResult:
        messages = []

        if conversation_history:
            history_text = "\n".join(
                f"{'내담자' if m['role'] == 'user' else '상담사'}: {m['content']}"
                for m in conversation_history[-6:]  # 최근 6개 대화만
            )
            messages.append({
                "role": "user",
                "content": f"[이전 대화 맥락]\n{history_text}\n\n[현재 내담자 발화]\n{user_input}"
            })
        else:
            messages.append({
                "role": "user",
                "content": f"[내담자 발화]\n{user_input}"
            })

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=ANALYSIS_SYSTEM_PROMPT,
            messages=messages,
        )

        raw = response.content[0].text
        # JSON 파싱 (코드블록 제거)
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0]

        data = json.loads(cleaned)

        return AnalysisResult(
            original_input=user_input,
            emotions=data["emotions"],
            core_needs=data["core_needs"],
            counseling_context=data["counseling_context"],
            enriched_prompt=data["enriched_prompt"],
        )


class ResponseAgent:
    """분석 결과를 바탕으로 상담 답변을 생성하는 에이전트"""

    def __init__(self, client: Anthropic, model: str = "claude-sonnet-4-20250514"):
        self.client = client
        self.model = model

    def generate(
        self,
        analysis: AnalysisResult,
        conversation_history: list[dict],
        feedback: str | None = None,
        previous_response: str | None = None,
    ) -> str:
        messages = []

        # 대화 이력을 messages 형식으로 전달
        for msg in conversation_history:
            messages.append({"role": msg["role"], "content": msg["content"]})

        # 현재 사용자 입력 + 분석 결과를 조합
        prompt_parts = [
            f"[내담자 발화]\n{analysis.original_input}",
            f"\n[상담 분석]\n- 감정: {', '.join(analysis.emotions)}",
            f"- 핵심 욕구: {', '.join(analysis.core_needs)}",
            f"- 상담 맥락: {analysis.counseling_context}",
            f"\n[답변 지시]\n{analysis.enriched_prompt}",
        ]

        if feedback and previous_response:
            prompt_parts.extend([
                f"\n[이전 답변 (개선 필요)]\n{previous_response}",
                f"\n[슈퍼바이저 피드백]\n{feedback}",
                "\n위 피드백을 반영하여 개선된 답변을 작성하세요.",
            ])

        messages.append({"role": "user", "content": "\n".join(prompt_parts)})

        response = self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=RESPONSE_SYSTEM_PROMPT,
            messages=messages,
        )

        return response.content[0].text


class FeedbackAgent:
    """답변의 상담학적 적절성을 검증하는 에이전트"""

    def __init__(self, client: Anthropic, model: str = "claude-sonnet-4-20250514"):
        self.client = client
        self.model = model

    def evaluate(
        self,
        user_input: str,
        analysis: AnalysisResult,
        response_text: str,
        conversation_history: list[dict],
    ) -> FeedbackResult:
        context_parts = [
            f"[내담자 발화]\n{user_input}",
            f"\n[분석 결과]",
            f"- 감정: {', '.join(analysis.emotions)}",
            f"- 핵심 욕구: {', '.join(analysis.core_needs)}",
            f"- 상담 맥락: {analysis.counseling_context}",
            f"\n[상담사 답변]\n{response_text}",
        ]

        if conversation_history:
            history_text = "\n".join(
                f"{'내담자' if m['role'] == 'user' else '상담사'}: {m['content']}"
                for m in conversation_history[-6:]
            )
            context_parts.insert(0, f"[이전 대화 맥락]\n{history_text}\n")

        messages = [{"role": "user", "content": "\n".join(context_parts)}]

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=FEEDBACK_SYSTEM_PROMPT,
            messages=messages,
        )

        raw = response.content[0].text
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0]

        data = json.loads(cleaned)

        return FeedbackResult(
            passed=data["passed"],
            score=data["score"],
            feedback=data["feedback"],
            issues=data.get("issues", []),
        )
