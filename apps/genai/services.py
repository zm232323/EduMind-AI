"""Single Gemini API integration service for EduMind AI (google-genai SDK).

All calls to the Gemini API live in this module. API credentials and model names
are read exclusively from Django settings / environment (.env) and never hardcoded.
"""

from html import escape
import json
import os
from typing import List, Literal

from django.conf import settings
import httpx2
import nh3
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field, ValidationError, field_validator


DEFAULT_TIMEOUT_MS = 35_000
FALLBACK_GEMINI_MODELS = ('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite', 'gemini-3.5-flash')
ALLOWED_HTML_TAGS = {'h3', 'h4', 'p', 'br', 'strong', 'em', 'code', 'ul', 'ol', 'li'}

_PLACEHOLDER_KEYS = {
    '',
    'your-gemini-api-key-here',
    'your-generative-ai-api-key-here',
    'replace-with-your-key',
}


class GenAIServiceError(Exception):
    """Domain error with a user-safe message and HTTP status code."""

    def __init__(self, code: str, http_status: int, user_message: str):
        super().__init__(user_message)
        self.code = code
        self.http_status = http_status
        self.user_message = user_message


# ---------------------------------------------------------------------------
# Sanitization helpers
# ---------------------------------------------------------------------------

def sanitize_plain_text(value: str) -> str:
    """Strip any raw HTML tags and normalize whitespace for safe storage/display."""
    cleaned = nh3.clean(str(value or ''), tags=set())
    # Decode nh3's ampersand entity so plain-text titles stay clean before Django auto-escaping.
    return cleaned.replace('&amp;', '&').strip()


def sanitize_html_fragment(html_fragment: str) -> str:
    """Scrub HTML so only benign formatting tags remain (no scripts, attrs, or URLs)."""
    return nh3.clean(str(html_fragment or ''), tags=ALLOWED_HTML_TAGS, attributes={})


def _p(text: str) -> str:
    return f'<p>{escape(sanitize_plain_text(text))}</p>'


# ---------------------------------------------------------------------------
# Pydantic schemas for structured JSON generation & strict validation
# ---------------------------------------------------------------------------

class StudyNoteSectionSchema(BaseModel):
    heading: str = Field(min_length=2, max_length=160)
    summary: str = Field(min_length=5, max_length=1200)
    key_points: List[str] = Field(min_length=1, max_length=6)
    quick_tip: str = Field(min_length=2, max_length=400)

    @field_validator('heading', 'summary', 'quick_tip')
    @classmethod
    def _clean_str(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Section field cannot be blank.')
        return cleaned

    @field_validator('key_points')
    @classmethod
    def _clean_points(cls, pts: List[str]) -> List[str]:
        cleaned = [sanitize_plain_text(p) for p in pts if sanitize_plain_text(p)]
        if not cleaned:
            raise ValueError('Section must contain at least one key point.')
        return cleaned


class TopicNotesSchema(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    overview: str = Field(min_length=5, max_length=1200)
    sections: List[StudyNoteSectionSchema] = Field(min_length=1, max_length=6)
    key_takeaways: List[str] = Field(min_length=1, max_length=6)

    @field_validator('title', 'overview')
    @classmethod
    def _clean_header(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Study note header field cannot be blank.')
        return cleaned

    @field_validator('key_takeaways')
    @classmethod
    def _clean_takeaways(cls, pts: List[str]) -> List[str]:
        cleaned = [sanitize_plain_text(p) for p in pts if sanitize_plain_text(p)]
        if not cleaned:
            raise ValueError('At least one takeaway is required.')
        return cleaned


class McqQuestionSchema(BaseModel):
    prompt: str = Field(min_length=5, max_length=600)
    options: List[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    difficulty: Literal['easy', 'medium', 'hard'] = 'medium'
    explanation: str = Field(min_length=3, max_length=600)

    @field_validator('prompt', 'explanation')
    @classmethod
    def _clean_text(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Question prompt and explanation cannot be empty.')
        return cleaned

    @field_validator('options')
    @classmethod
    def _validate_options(cls, opts: List[str]) -> List[str]:
        cleaned = [sanitize_plain_text(o) for o in opts if sanitize_plain_text(o)]
        if len(cleaned) != 4:
            raise ValueError('Each MCQ must contain exactly 4 non-empty options.')
        if len({o.lower() for o in cleaned}) < 4:
            raise ValueError('All 4 MCQ options must be distinct.')
        return cleaned


class McqBatchSchema(BaseModel):
    topic: str = Field(min_length=2, max_length=200)
    questions: List[McqQuestionSchema] = Field(min_length=1, max_length=10)

    @field_validator('topic')
    @classmethod
    def _clean_topic(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Topic cannot be empty.')
        return cleaned


class ConceptExplanationSchema(BaseModel):
    concept: str = Field(min_length=2, max_length=180)
    simple_definition: str = Field(min_length=5, max_length=1000)
    everyday_analogy: str = Field(min_length=5, max_length=800)
    step_by_step: List[str] = Field(min_length=1, max_length=6)
    common_mistake: str = Field(min_length=3, max_length=600)

    @field_validator('concept', 'simple_definition', 'everyday_analogy', 'common_mistake')
    @classmethod
    def _clean_str(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Explanation field cannot be blank.')
        return cleaned

    @field_validator('step_by_step')
    @classmethod
    def _clean_steps(cls, steps: List[str]) -> List[str]:
        cleaned = [sanitize_plain_text(s) for s in steps if sanitize_plain_text(s)]
        if not cleaned:
            raise ValueError('Include at least one explanation step.')
        return cleaned


class TextSummarySchema(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    tldr: str = Field(min_length=5, max_length=900)
    key_points: List[str] = Field(min_length=1, max_length=8)
    important_terms: List[str] = Field(default_factory=list, max_length=8)

    @field_validator('title', 'tldr')
    @classmethod
    def _clean_str(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Summary title and TL;DR cannot be blank.')
        return cleaned

    @field_validator('key_points', 'important_terms')
    @classmethod
    def _clean_list(cls, items: List[str]) -> List[str]:
        return [sanitize_plain_text(i) for i in items if sanitize_plain_text(i)]


class StudentAnswerSchema(BaseModel):
    direct_answer: str = Field(min_length=3, max_length=1400)
    explanation_steps: List[str] = Field(min_length=1, max_length=6)
    study_tip: str = Field(min_length=3, max_length=500)

    @field_validator('direct_answer', 'study_tip')
    @classmethod
    def _clean_str(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v)
        if not cleaned:
            raise ValueError('Answer text cannot be empty.')
        return cleaned

    @field_validator('explanation_steps')
    @classmethod
    def _clean_steps(cls, steps: List[str]) -> List[str]:
        cleaned = [sanitize_plain_text(s) for s in steps if sanitize_plain_text(s)]
        if not cleaned:
            raise ValueError('Include at least one explanation step.')
        return cleaned


# ---------------------------------------------------------------------------
# Client & Gemini API invocation (single integration boundary)
# ---------------------------------------------------------------------------

def get_gemini_config() -> tuple[str, str]:
    """Read GEMINI_API_KEY and GEMINI_MODEL from Django settings / environment."""
    api_key = (
        getattr(settings, 'GEMINI_API_KEY', '')
        or os.getenv('GEMINI_API_KEY', '')
        or os.getenv('GENAI_API_KEY', '')
    ).strip()
    model_name = (
        getattr(settings, 'GEMINI_MODEL', '')
        or os.getenv('GEMINI_MODEL', '')
        or os.getenv('GENAI_MODEL', '')
        or 'gemini-2.5-flash'
    ).strip()

    if api_key.lower() in _PLACEHOLDER_KEYS:
        raise GenAIServiceError(
            code='missing_key',
            http_status=503,
            user_message=(
                'Gemini API key is not configured yet. '
                'Set GEMINI_API_KEY and GEMINI_MODEL in your .env file to enable AI generation.'
            ),
        )
    return api_key, model_name


def create_gemini_client() -> tuple[genai.Client, str]:
    """Build an authenticated google-genai Client and resolve the configured model name."""
    api_key, model_name = get_gemini_config()
    return _create_client(api_key), model_name


def map_gemini_exception(exc: Exception) -> GenAIServiceError:
    """Translate google-genai / network exceptions into user-friendly GenAIServiceError."""
    if isinstance(exc, GenAIServiceError):
        return exc
    if isinstance(exc, genai_errors.APIError):
        status_code = getattr(exc, 'code', None)
        err_text = str(exc).lower()
        if status_code == 429 or 'resource_exhausted' in err_text or 'rate' in err_text:
            return GenAIServiceError(
                'rate_limit',
                429,
                'The Gemini API rate limit was reached. Please wait a moment and try again.',
            )
        if status_code in (401, 403) or 'api_key' in err_text or 'permission' in err_text:
            return GenAIServiceError(
                'invalid_key',
                503,
                'Gemini API authentication failed. Verify GEMINI_API_KEY in your .env file.',
            )
        if status_code in (408, 504) or 'deadline' in err_text or 'timeout' in err_text:
            return GenAIServiceError(
                'timeout',
                504,
                'The AI request timed out. Please try again with a shorter prompt.',
            )
        if status_code == 503 or 'unavailable' in err_text or 'high demand' in err_text:
            return GenAIServiceError(
                'unavailable',
                503,
                'The Gemini service is temporarily busy. Please try again in a moment.',
            )
        return GenAIServiceError(
            'api_error',
            502,
            'The Gemini service returned an unexpected error. Please try again shortly.',
        )
    if isinstance(exc, (TimeoutError, httpx2.TimeoutException)):
        return GenAIServiceError(
            'timeout',
            504,
            'Connection to the Gemini API timed out. Please try again.',
        )
    return GenAIServiceError(
        'api_error',
        502,
        'Unable to reach the Gemini service right now. Please check your network and try again.',
    )


def _create_client(api_key: str) -> genai.Client:
    """Create a configured google-genai Client with a bounded HTTP timeout."""
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=DEFAULT_TIMEOUT_MS,
            retry_options=types.HttpRetryOptions(attempts=2, initial_delay=1.0),
        ),
    )


def _is_model_failover_eligible(exc: Exception) -> bool:
    """Return True when a model error is due to outage, deadline timeout, per-model quota, or deprecation."""
    if isinstance(exc, (TimeoutError, httpx2.TimeoutException)):
        return True
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, 'code', None)
        msg = str(exc).lower()
        if code in (404, 408, 429, 500, 503, 504):
            return True
        if any(tok in msg for tok in ('deadline_exceeded', 'unavailable', 'not_found', 'high demand', 'timeout', 'resource_exhausted')):
            return True
    return False


def generate_content_with_failover(
    client: genai.Client,
    primary_model: str,
    *,
    contents,
    config: types.GenerateContentConfig,
    allow_failover: bool = True,
) -> tuple[object, str]:
    """Call primary_model from .env first; optionally fail over to healthy Flash models on 503/504/404."""
    candidates = [primary_model]
    if allow_failover:
        for fb in FALLBACK_GEMINI_MODELS:
            if fb != primary_model:
                candidates.append(fb)

    last_exc = None
    for idx, candidate in enumerate(candidates):
        try:
            response = client.models.generate_content(
                model=candidate,
                contents=contents,
                config=config,
            )
            return response, candidate
        except Exception as exc:
            last_exc = exc
            has_next = idx < (len(candidates) - 1)
            if has_next and _is_model_failover_eligible(exc):
                continue
            raise
    raise last_exc


def _generate_structured(prompt: str, schema_cls: type[BaseModel], system_instruction: str) -> tuple[BaseModel, str]:
    """Execute a structured-JSON Gemini API request and validate with Pydantic."""
    api_key, model_name = get_gemini_config()
    client = _create_client(api_key)

    try:
        response, used_model = generate_content_with_failover(
            client,
            model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type='application/json',
                response_schema=schema_cls,
                temperature=0.4,
            ),
        )
    except Exception as exc:
        raise map_gemini_exception(exc) from exc

    parsed = getattr(response, 'parsed', None)
    try:
        if isinstance(parsed, schema_cls):
            validated = schema_cls.model_validate(parsed.model_dump())
        elif parsed is not None:
            validated = schema_cls.model_validate(parsed)
        else:
            raw_text = (getattr(response, 'text', '') or '').strip()
            if not raw_text:
                raise ValueError('Empty response body from Gemini.')
            validated = schema_cls.model_validate(json.loads(raw_text))
    except (ValidationError, json.JSONDecodeError, ValueError, TypeError) as exc:
        raise GenAIServiceError(
            'bad_response',
            502,
            'The AI returned a malformed or incomplete response. Please try generating again.',
        ) from exc

    return validated, used_model


# ---------------------------------------------------------------------------
# Public Study & Teacher Generation Functions
# ---------------------------------------------------------------------------

def generate_topic_notes(topic_text: str, subject_name: str = '') -> dict:
    """Generate structured, sanitized study notes for a curriculum topic."""
    topic_clean = sanitize_plain_text(topic_text)
    if len(topic_clean) < 2:
        raise GenAIServiceError('validation', 400, 'Please enter a topic name to generate study notes.')

    ctx = f' in the subject "{sanitize_plain_text(subject_name)}"' if subject_name else ''
    prompt = (
        f'Create well-structured, concise study notes for a student learning "{topic_clean}"{ctx}. '
        'Include 2 to 4 clear sections, bulleted key points, a quick tip per section, and overall key takeaways.'
    )
    data, model_name = _generate_structured(
        prompt,
        TopicNotesSchema,
        'You are EduMind AI, an accurate, supportive academic study assistant. Write clear, factual notes.',
    )

    sections_html = []
    plain_lines = [data.title, data.overview]
    for sec in data.sections:
        pts_html = ''.join(f'<li>{escape(pt)}</li>' for pt in sec.key_points)
        sections_html.append(
            f'<h4>{escape(sec.heading)}</h4>'
            f'{_p(sec.summary)}'
            f'<ul>{pts_html}</ul>'
            f'<p><strong>Quick Tip:</strong> {escape(sec.quick_tip)}</p>'
        )
        plain_lines.append(f'{sec.heading}: {sec.summary}')
        plain_lines.extend(f'- {pt}' for pt in sec.key_points)

    takeaway_html = ''.join(f'<li>{escape(t)}</li>' for t in data.key_takeaways)
    raw_html = (
        f'<h3>{escape(data.title)}</h3>'
        f'{_p(data.overview)}'
        + ''.join(sections_html)
        + f'<h4>Key Takeaways</h4><ul>{takeaway_html}</ul>'
    )
    return {
        'title': data.title,
        'rendered_html': sanitize_html_fragment(raw_html),
        'plain_text': '\n'.join(plain_lines),
        'structured_json': data.model_dump(),
        'model_name': model_name,
    }


def generate_practice_mcqs(
    topic_text: str,
    count: int = 4,
    difficulty: str = 'medium',
    subject_name: str = '',
) -> dict:
    """Generate structured 4-option MCQs validated via Pydantic for students or teachers."""
    topic_clean = sanitize_plain_text(topic_text)
    if len(topic_clean) < 2:
        raise GenAIServiceError('validation', 400, 'Please enter a topic before generating MCQs.')

    bounded_count = max(1, min(8, int(count)))
    diff_clean = difficulty if difficulty in ('easy', 'medium', 'hard') else 'medium'
    ctx = f' for "{sanitize_plain_text(subject_name)}"' if subject_name else ''

    prompt = (
        f'Generate exactly {bounded_count} multiple-choice questions on "{topic_clean}"{ctx} '
        f'at "{diff_clean}" difficulty. Each question MUST have exactly 4 distinct options, '
        'a 0-based correct_index (0, 1, 2, or 3), and a brief explanation of why the answer is correct.'
    )
    data, model_name = _generate_structured(
        prompt,
        McqBatchSchema,
        'You are an expert educator creating fair, unambiguous 4-option MCQs in strict JSON format.',
    )

    letters = ['A', 'B', 'C', 'D']
    blocks = [f'<h3>Practice MCQs: {escape(data.topic)}</h3>']
    plain_lines = [f'Practice MCQs: {data.topic}']
    for idx, q in enumerate(data.questions, start=1):
        opts_html = ''.join(
            f'<li><strong>{letters[i]}.</strong> {escape(opt)}</li>'
            for i, opt in enumerate(q.options)
        )
        blocks.append(
            f'<h4>Q{idx}. {escape(q.prompt)}</h4>'
            f'<ul>{opts_html}</ul>'
            f'<p><em>Answer: {letters[q.correct_index]}</em> — {escape(q.explanation)}</p>'
        )
        plain_lines.append(f'Q{idx}. {q.prompt} (Answer: {letters[q.correct_index]})')

    return {
        'title': f'MCQs: {data.topic}',
        'rendered_html': sanitize_html_fragment(''.join(blocks)),
        'plain_text': '\n'.join(plain_lines),
        'structured_json': data.model_dump(),
        'model_name': model_name,
    }


def explain_concept_simply(concept_text: str, subject_name: str = '') -> dict:
    """Explain a difficult concept using plain language and a real-world analogy."""
    concept_clean = sanitize_plain_text(concept_text)
    if len(concept_clean) < 2:
        raise GenAIServiceError('validation', 400, 'Please enter a concept to explain.')

    ctx = f' in {sanitize_plain_text(subject_name)}' if subject_name else ''
    prompt = (
        f'Explain "{concept_clean}"{ctx} in simple, beginner-friendly language. '
        'Include a plain definition, a memorable everyday analogy, 3 to 5 clear steps, and one common mistake to avoid.'
    )
    data, model_name = _generate_structured(
        prompt,
        ConceptExplanationSchema,
        'You are a patient tutor who explains complex academic ideas simply without jargon.',
    )
    steps_html = ''.join(f'<li>{escape(step)}</li>' for step in data.step_by_step)
    raw_html = (
        f'<h3>{escape(data.concept)}</h3>'
        f'{_p(data.simple_definition)}'
        f'<h4>Everyday Analogy</h4>{_p(data.everyday_analogy)}'
        f'<h4>Step-by-Step Intuition</h4><ol>{steps_html}</ol>'
        f'<p><strong>Watch Out For:</strong> {escape(data.common_mistake)}</p>'
    )
    return {
        'title': f'Simple Explanation: {data.concept}',
        'rendered_html': sanitize_html_fragment(raw_html),
        'plain_text': f'{data.concept}: {data.simple_definition}\nAnalogy: {data.everyday_analogy}',
        'structured_json': data.model_dump(),
        'model_name': model_name,
    }


def summarize_study_text(pasted_text: str) -> dict:
    """Summarize student-pasted reading notes or textbook passages."""
    text_clean = sanitize_plain_text(pasted_text)
    if len(text_clean) < 20:
        raise GenAIServiceError(
            'validation',
            400,
            'Please paste at least a short paragraph (20+ characters) to summarize.',
        )
    bounded_text = text_clean[:8000]
    prompt = (
        'Summarize the following educational passage into a concise TL;DR, bulleted key points, '
        f'and important terms:\n\n{bounded_text}'
    )
    data, model_name = _generate_structured(
        prompt,
        TextSummarySchema,
        'You summarize study material faithfully without inventing facts outside the text.',
    )
    pts_html = ''.join(f'<li>{escape(pt)}</li>' for pt in data.key_points)
    terms_html = (
        '<h4>Key Terms</h4><p>' + ', '.join(f'<code>{escape(t)}</code>' for t in data.important_terms) + '</p>'
        if data.important_terms
        else ''
    )
    raw_html = (
        f'<h3>{escape(data.title)}</h3>'
        f'<p><strong>TL;DR:</strong> {escape(data.tldr)}</p>'
        f'<h4>Key Points</h4><ul>{pts_html}</ul>'
        f'{terms_html}'
    )
    return {
        'title': data.title,
        'rendered_html': sanitize_html_fragment(raw_html),
        'plain_text': f'{data.title}\n{data.tldr}\n' + '\n'.join(f'- {p}' for p in data.key_points),
        'structured_json': data.model_dump(),
        'model_name': model_name,
    }


def answer_student_question(question_text: str, subject_name: str = '') -> dict:
    """Answer an educational question with clear steps and a study tip."""
    q_clean = sanitize_plain_text(question_text)
    if len(q_clean) < 3:
        raise GenAIServiceError('validation', 400, 'Please enter your question first.')

    ctx = f' (Subject context: {sanitize_plain_text(subject_name)})' if subject_name else ''
    prompt = f'Answer this student question clearly and step by step{ctx}: {q_clean}'
    data, model_name = _generate_structured(
        prompt,
        StudentAnswerSchema,
        'You are EduMind AI Tutor. Give direct, accurate, encouraging academic answers.',
    )
    steps_html = ''.join(f'<li>{escape(step)}</li>' for step in data.explanation_steps)
    raw_html = (
        f'<h3>Answer</h3>'
        f'{_p(data.direct_answer)}'
        f'<h4>Step-by-Step Reasoning</h4><ol>{steps_html}</ol>'
        f'<p><strong>Study Tip:</strong> {escape(data.study_tip)}</p>'
    )
    return {
        'title': q_clean[:120],
        'rendered_html': sanitize_html_fragment(raw_html),
        'plain_text': f'{data.direct_answer}\n' + '\n'.join(data.explanation_steps),
        'structured_json': data.model_dump(),
        'model_name': model_name,
    }


def validate_mcq_draft_payload(questions_payload: list) -> list[dict]:
    """Validate and sanitize teacher-edited MCQ questions before persisting to a Quiz."""
    if not isinstance(questions_payload, list) or not questions_payload:
        raise GenAIServiceError('validation', 400, 'At least one valid MCQ question is required.')

    validated_list = []
    for idx, item in enumerate(questions_payload, start=1):
        try:
            q_obj = McqQuestionSchema.model_validate(item)
            validated_list.append(q_obj.model_dump())
        except ValidationError as exc:
            first_err = exc.errors()[0].get('msg', 'Invalid question fields.') if exc.errors() else 'Invalid question.'
            raise GenAIServiceError('validation', 400, f'Question {idx}: {first_err}') from exc
    return validated_list
