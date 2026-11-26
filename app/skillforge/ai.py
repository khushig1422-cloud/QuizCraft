"""Pluggable AI question-generation scaffolding for SkillForge.

SkillForge works without an AI provider: the built-in sample bank keeps it
usable. When an OpenAI-compatible provider is configured through environment
variables, ``skillforge-refresh`` can ask it for fresh questions, validate every
item and add it to the question bank.

Required configuration for the default provider:

    SKILLFORGE_AI_PROVIDER=openai
    SKILLFORGE_AI_API_KEY=<your provider key>
    SKILLFORGE_AI_MODEL=<model name, e.g. gpt-4o-mini>
    SKILLFORGE_AI_BASE_URL=https://api.openai.com/v1   # optional override

No key is invented or hardcoded here. If the provider is not configured,
``get_provider()`` returns ``None`` and the refresh command explains exactly
what is missing instead of pretending that generation happened.
"""

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

from flask import current_app

from ..models import SkillForgeQuestion
from .catalog import get_level, get_subject, subject_level_pairs
from .service import (
    SESSION_SIZE,
    insert_generated_batch,
    question_count_for_pair,
    random_topic_for,
    validate_question_payload,
)

REQUEST_TIMEOUT_SECONDS = 45


class AIProviderError(RuntimeError):
    """Raised when an AI provider is missing, misconfigured or unavailable."""


class QuestionProvider:
    """Small provider interface so new AI services can be added easily."""

    name = "base"

    def generate(self, subject, level, topic, count):
        raise NotImplementedError


class OpenAICompatibleProvider(QuestionProvider):
    """OpenAI-compatible chat-completions provider (stdlib only, no SDK)."""

    name = "openai"

    def __init__(self, api_key, model, base_url):
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    def _prompt(self, subject, level, topic, count):
        topic_line = f"Focus topic: {topic}." if topic else "Use any suitable topic."
        return (
            "You are writing multiple-choice practice questions for a student "
            "learning platform. Return ONLY a JSON array, with no markdown "
            "fences and no commentary. Each array item must be an object with "
            "exactly these keys: topic (string), prompt (string), options "
            "(array of exactly four strings), correct (one of A, B, C, D) and "
            "explanation (short string explaining why the correct option is "
            "right). Avoid duplicate or trivial questions.\n\n"
            f"Subject: {subject['name']}\n"
            f"Level: {level['name']}\n"
            f"{topic_line}\n"
            f"Generate {count} questions."
        )

    def generate(self, subject, level, topic, count):
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You produce accurate educational JSON only.",
                },
                {
                    "role": "user",
                    "content": self._prompt(subject, level, topic, count),
                },
            ],
            "temperature": 0.7,
        }

        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise AIProviderError(
                f"AI provider returned HTTP {exc.code}. Check the API key, "
                "model name and provider status."
            ) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AIProviderError(
                "Could not reach the AI provider. Check the network connection "
                "or try again later."
            ) from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AIProviderError(
                "The AI provider returned an unexpected response. No questions "
                "were saved."
            ) from exc

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "The AI provider response did not contain any question content."
            ) from exc

        return _parse_question_json(content)


def _parse_question_json(content):
    """Parse a JSON array, tolerating an accidental markdown code fence."""
    text = (content or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise AIProviderError(
            "The AI provider did not return valid JSON. No questions were saved."
        ) from exc

    if isinstance(data, dict):
        data = data.get("questions", [])
    if not isinstance(data, list):
        return []

    validated = []
    for item in data:
        question = validate_question_payload(item)
        if question is not None:
            validated.append(question)
    return validated


def get_provider(app=None):
    """Return a configured provider, or ``None`` when none is configured."""
    app = app or current_app
    provider_name = (app.config.get("SKILLFORGE_AI_PROVIDER") or "").strip().lower()
    if not provider_name or provider_name in {"none", "disabled", "off"}:
        return None

    if provider_name not in {"openai", "openai-compatible", "compatible"}:
        raise AIProviderError(
            f"Unsupported SKILLFORGE_AI_PROVIDER value: {provider_name!r}. "
            "Supported values: openai (any OpenAI-compatible endpoint)."
        )

    api_key = (app.config.get("SKILLFORGE_AI_API_KEY") or "").strip()
    model = (app.config.get("SKILLFORGE_AI_MODEL") or "").strip()
    base_url = (
        app.config.get("SKILLFORGE_AI_BASE_URL") or "https://api.openai.com/v1"
    ).strip()

    if not api_key:
        raise AIProviderError(
            "SKILLFORGE_AI_PROVIDER is set but SKILLFORGE_AI_API_KEY is missing. "
            "Add your provider key to .env before refreshing the bank."
        )
    if not model:
        raise AIProviderError(
            "SKILLFORGE_AI_PROVIDER is set but SKILLFORGE_AI_MODEL is missing. "
            "Add a model name (for example gpt-4o-mini) to .env."
        )

    return OpenAICompatibleProvider(api_key=api_key, model=model, base_url=base_url)


def _normalise_prompt(prompt):
    return " ".join((prompt or "").split()).strip().lower()


def _dedupe_batch(items):
    """Remove repeated prompts from one generated batch, preserving order."""
    seen = set()
    unique = []
    for item in items:
        key = _normalise_prompt(item.get("prompt"))
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _generate_for_pair(provider, subject, level, count):
    """Generate and fully validate one batch before touching the database."""
    topic = random_topic_for(subject["slug"], level["slug"])
    items = provider.generate(subject, level, topic, count)
    unique = _dedupe_batch(items)

    if len(unique) < count:
        # All-or-nothing: never save a half-valid batch.
        return {
            "created": 0,
            "duplicates": len(items) - len(unique),
            "rejected": len(unique),
            "errors": [
                f"{subject['name']} / {level['name']}: provider returned "
                f"{len(unique)} valid unique question(s); {count} required, "
                "so the batch was not saved."
            ],
        }

    inserted = insert_generated_batch(subject, level, unique, source="ai")
    return {
        "created": inserted["created"],
        "duplicates": len(items) - len(unique) + inserted["duplicates"],
        "rejected": 0,
        "errors": [],
    }


def _utc_date(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(timezone.utc).date()


def _ai_refreshed_today(subject_slug, level_slug):
    """Daily guard: has AI already added questions for this pair today?"""
    today = datetime.now(timezone.utc).date()
    rows = (
        SkillForgeQuestion.query.with_entities(SkillForgeQuestion.created_at)
        .filter(
            SkillForgeQuestion.subject_slug == subject_slug,
            SkillForgeQuestion.level_slug == level_slug,
            SkillForgeQuestion.source == "ai",
        )
        .all()
    )
    return any(_utc_date(row[0]) == today for row in rows)


def generate_for_pair(
    subject_slug,
    level_slug,
    count=SESSION_SIZE,
    provider=None,
    only_if_short=False,
):
    """Generate one validated batch for a single subject/level pair.

    Used both by the CLI and by the on-demand fallback in the service layer.
    Returns ``None`` when no provider is configured and ``only_if_short`` is
    false; raises ``AIProviderError`` for invalid catalog entries.
    """
    subject = get_subject(subject_slug)
    if subject is None:
        raise AIProviderError(f"Unknown subject: {subject_slug}")
    level = get_level(subject, level_slug)
    if level is None:
        raise AIProviderError(
            f"Unknown level {level_slug!r} for subject {subject_slug!r}"
        )

    if only_if_short and question_count_for_pair(subject_slug, level_slug) >= count:
        return {
            "created": 0,
            "duplicates": 0,
            "rejected": 0,
            "skipped": True,
            "errors": [],
        }

    provider = provider or get_provider()
    if provider is None:
        return None
    return _generate_for_pair(provider, subject, level, count)


def refresh_question_bank(
    subject_slug=None,
    level_slug=None,
    count=SESSION_SIZE,
    provider=None,
    force=False,
):
    """Generate, validate and store a full batch for each catalog pair.

    The default batch size is 15. A pair that already received AI questions
    today is skipped unless ``force`` is set, so scheduling this command daily
    does not regenerate questions on every run. Per-pair failures are
    collected so one bad request does not discard the whole refresh.
    """
    provider = provider or get_provider()
    if provider is None:
        raise AIProviderError(
            "AI generation is not configured. Set SKILLFORGE_AI_PROVIDER, "
            "SKILLFORGE_AI_API_KEY and SKILLFORGE_AI_MODEL in .env. Until then "
            "SkillForge continues to use its labelled sample question bank."
        )

    if subject_slug:
        subject = get_subject(subject_slug)
        if subject is None:
            raise AIProviderError(f"Unknown subject: {subject_slug}")
        if level_slug:
            level = get_level(subject, level_slug)
            if level is None:
                raise AIProviderError(
                    f"Unknown level {level_slug!r} for subject {subject_slug!r}"
                )
            pairs = [(subject, level)]
        else:
            pairs = [(subject, level) for level in subject["levels"]]
    else:
        pairs = subject_level_pairs()

    report = {
        "created": 0,
        "duplicates": 0,
        "rejected": 0,
        "skipped": 0,
        "errors": [],
    }

    for subject, level in pairs:
        if not force and _ai_refreshed_today(subject["slug"], level["slug"]):
            report["skipped"] += 1
            continue

        try:
            result = _generate_for_pair(provider, subject, level, count)
        except AIProviderError as exc:
            report["errors"].append(
                f"{subject['name']} / {level['name']}: {exc}"
            )
            continue
        except Exception as exc:  # pragma: no cover - live provider safety net
            report["errors"].append(
                f"{subject['name']} / {level['name']}: unexpected error: {exc}"
            )
            continue

        report["created"] += result["created"]
        report["duplicates"] += result["duplicates"]
        report["rejected"] += result["rejected"]
        report["errors"].extend(result["errors"])

    return report


def provider_status(app=None):
    """Human-readable status used by the CLI and templates."""
    try:
        provider = get_provider(app)
    except AIProviderError as exc:
        return {"configured": False, "message": str(exc)}
    if provider is None:
        return {
            "configured": False,
            "message": (
                "No AI provider configured. SkillForge is using labelled sample "
                "questions. Set SKILLFORGE_AI_PROVIDER, SKILLFORGE_AI_API_KEY "
                "and SKILLFORGE_AI_MODEL to enable generation."
            ),
        }
    return {"configured": True, "message": f"AI provider: {provider.name}"}
