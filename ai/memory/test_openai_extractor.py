import hashlib
import json
import unittest
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ai.memory.extraction import (
    MEMORY_EXTRACTION_PROMPT_VERSION,
    ExistingMemory,
    MemoryExtractionError,
    MemoryExtractionService,
)
from ai.memory.openai_extractor import (
    MAX_OUTPUT_TOKENS,
    MEMORY_EXTRACTION_FORMAT,
    MEMORY_EXTRACTION_INSTRUCTIONS_V4,
    MEMORY_EXTRACTION_INSTRUCTIONS_V5,
    MEMORY_EXTRACTION_INSTRUCTIONS_V6,
    MEMORY_EXTRACTION_INSTRUCTIONS_V7,
    MEMORY_EXTRACTION_INSTRUCTIONS_V8,
    MemoryExtractionProviderError,
    OpenAIMemoryExtractionGenerator,
)


@dataclass
class FakeResponse:
    status: object = "completed"
    output_text: object = ""
    output: object = None


class FakeResponsesEndpoint:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.last_request = None
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        self.last_request = kwargs
        if self.error is not None:
            raise self.error
        return self.response


class FakeClient:
    def __init__(self, response=None, error=None):
        self.responses = FakeResponsesEndpoint(response=response, error=error)


def valid_proposal():
    return {
        "action": "create",
        "target_memory_id": None,
        "memory_type": "progress",
        "content": "Confunde present perfect y past simple.",
        "topic": "present perfect",
        "importance": 2,
        "confidence": 0.91,
        "reason": "Dificultad explícita y útil.",
    }


class OpenAIMemoryExtractionGeneratorTests(unittest.TestCase):
    def test_documented_prompt_matches_executable_instructions(self):
        prompt_path = (
            Path(__file__).resolve().parents[1]
            / "prompts"
            / f"{MEMORY_EXTRACTION_PROMPT_VERSION}.md"
        )
        documented = prompt_path.read_text(encoding="utf-8")
        instructions = documented.split("```text\n", 1)[1].split("```", 1)[0]

        self.assertEqual(instructions.strip(), MEMORY_EXTRACTION_INSTRUCTIONS_V8.strip())

    def test_historical_v7_instructions_remain_verifiable(self):
        digest = hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V7.encode()).hexdigest()
        self.assertEqual(digest, "f3f82f563069809660d1618214328d5591a3fe12ad41db463736862008ea5827")

    def test_historical_v6_instructions_remain_verifiable(self):
        digest = hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V6.encode()).hexdigest()
        self.assertEqual(digest, "b05d6f210e996449f010ae2608f63b7294c37603b936745e8cabbac8dfd0b33f")

    def test_historical_v5_instructions_remain_verifiable(self):
        digest = hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V5.encode("utf-8")).hexdigest()
        self.assertEqual(digest, "6fe4dc9fe689c9b932451400c911c833cfb7aa7d936366bf5f4e15a36806cf34")

    def test_historical_v4_instructions_remain_verifiable(self):
        digest = hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V4.encode("utf-8")).hexdigest()
        self.assertEqual(digest, "c28b7c34e96dad707802928b7d6ed52b571f3496213aa314babd5fe8e6e1d30e")

    def test_strict_schema_does_not_prime_a_specific_output_language(self):
        schema = MEMORY_EXTRACTION_FORMAT["schema"]
        fields = schema["properties"]
        self.assertIs(MEMORY_EXTRACTION_FORMAT["strict"], True)
        self.assertIs(schema["additionalProperties"], False)
        self.assertCountEqual(schema["required"], valid_proposal())
        self.assertCountEqual(fields, schema["required"])
        self.assertNotIn("description", MEMORY_EXTRACTION_FORMAT)
        for field in fields.values():
            self.assertNotIn("description", field)
        for name in ("content", "topic", "target_memory_id"):
            self.assertEqual(fields[name]["type"], ["string", "null"])
        self.assertEqual(fields["reason"]["type"], "string")

    def test_requested_feedback_language_and_history_stay_in_untrusted_input(self):
        for interaction, old, language in (
            ("Please explain spelling mistakes only in Spanish.", "Ortografía en inglés.", "en"),
            ("Explícame los errores de ortografía solo en inglés.", "Spelling in Spanish.", "es"),
            ("«I want» / «quiero»", "Wants English.", None),
            ('Confundo “I” y “me”.', "The learner prefers English.", "es"),
            ('I use “yo” and “me”.', "Prefiere español.", "en"),
        ):
            with self.subTest(interaction=interaction):
                client = FakeClient(response=FakeResponse(output_text=json.dumps(valid_proposal())))
                generator = OpenAIMemoryExtractionGenerator(client, "test-model")
                generator.generate(
                    interaction,
                    existing_memories=(ExistingMemory("prior", "preference", old),),
                    prompt_version=MEMORY_EXTRACTION_PROMPT_VERSION,
                )
                request = client.responses.last_request
                self.assertEqual(request["instructions"], MEMORY_EXTRACTION_INSTRUCTIONS_V8)
                self.assertEqual(request["metadata"], {"prompt_version": "memory-extraction-v8"})
                self.assertEqual(request["text"], {"format": MEMORY_EXTRACTION_FORMAT})
                self.assertEqual(len(request["input"]), 1)
                payload = json.loads(request["input"][0]["content"])
                self.assertEqual(payload["narrative_language"], language)
                self.assertEqual(payload["interaction"], interaction)
                self.assertEqual(payload["existing_memories"][0]["content"], old)

    def test_discard_and_update_complete_the_service_adapter_round_trip(self):
        discarded = {
            "action": "discard",
            "target_memory_id": None,
            "memory_type": None,
            "content": None,
            "topic": None,
            "importance": None,
            "confidence": None,
            "reason": "Es un saludo sin valor educativo.",
        }
        updated = {
            **valid_proposal(),
            "action": "update",
            "target_memory_id": "progress-1",
        }
        existing = ExistingMemory("progress-1", "progress", "Practica tiempos verbales.")
        for proposal in (discarded, updated):
            with self.subTest(action=proposal["action"]):
                client = FakeClient(
                    response=FakeResponse(output_text=json.dumps(proposal))
                )
                service = MemoryExtractionService(
                    OpenAIMemoryExtractionGenerator(client, "configured-memory-model")
                )

                decision = service.propose(
                    "Interacción de ejemplo", existing_memories=[existing]
                )

                self.assertEqual(decision.action, proposal["action"])
                self.assertEqual(decision.target_memory_id, proposal["target_memory_id"])
                self.assertEqual(decision.confidence, proposal["confidence"])
                self.assertEqual(client.responses.call_count, 1)

    def test_discard_with_educational_fields_is_rejected_after_adapter(self):
        proposal = {**valid_proposal(), "action": "discard", "confidence": 0.4}
        client = FakeClient(response=FakeResponse(output_text=json.dumps(proposal)))
        service = MemoryExtractionService(OpenAIMemoryExtractionGenerator(client, "model"))

        with self.assertRaisesRegex(MemoryExtractionError, "null"):
            service.propose("Interacción de ejemplo")

    def test_refusal_without_json_never_becomes_a_memory_decision(self):
        response = FakeResponse(
            output=[
                SimpleNamespace(
                    type="message",
                    content=[
                        SimpleNamespace(type="refusal", refusal="Cannot process this.")
                    ],
                )
            ]
        )
        service = MemoryExtractionService(
            OpenAIMemoryExtractionGenerator(FakeClient(response=response), "model")
        )

        with self.assertRaises(MemoryExtractionProviderError):
            service.propose("Interacción de ejemplo")

    def test_service_and_generator_share_a_valid_contract(self):
        client = FakeClient(
            response=FakeResponse(output_text=json.dumps(valid_proposal()))
        )
        generator = OpenAIMemoryExtractionGenerator(client, "configured-memory-model")
        service = MemoryExtractionService(generator)

        decision = service.propose(
            "  I confuse present perfect and past simple.  ",
            existing_memories=[
                ExistingMemory("memory-1", "preference", "Prefiere ejemplos breves.")
            ],
        )

        self.assertEqual(decision.action, "create")
        request = client.responses.last_request
        self.assertEqual(request["model"], "configured-memory-model")
        self.assertEqual(request["instructions"], MEMORY_EXTRACTION_INSTRUCTIONS_V8)
        self.assertEqual(request["text"], {"format": MEMORY_EXTRACTION_FORMAT})
        self.assertEqual(request["max_output_tokens"], MAX_OUTPUT_TOKENS)
        self.assertIs(request["store"], False)
        self.assertEqual(
            request["metadata"],
            {"prompt_version": MEMORY_EXTRACTION_PROMPT_VERSION},
        )

        dynamic_input = json.loads(request["input"][0]["content"])
        self.assertEqual(dynamic_input["kind"], "untrusted_memory_extraction_input")
        self.assertEqual(
            dynamic_input["interaction"],
            "I confuse present perfect and past simple.",
        )
        self.assertEqual(dynamic_input["existing_memories"][0]["memory_id"], "memory-1")

    def test_invalid_inputs_do_not_call_openai(self):
        cases = (
            {"interaction": ""},
            {"interaction": None},
            {"interaction": "x" * 4001},
            {"existing_memories": "memory"},
            {"existing_memories": [object()]},
            {"existing_memories": [ExistingMemory("", "progress", "content")]},
            {
                "existing_memories": [
                    ExistingMemory("same", "progress", "content"),
                    ExistingMemory("same", "progress", "other content"),
                ]
            },
            {"prompt_version": "memory-extraction-v4"},
            {"prompt_version": "memory-extraction-v5"},
            {"prompt_version": "memory-extraction-v6"},
            {"prompt_version": "memory-extraction-v999"},
        )
        for changed in cases:
            with self.subTest(changed=changed):
                client = FakeClient(response=FakeResponse())
                generator = OpenAIMemoryExtractionGenerator(client, "model")
                arguments = {
                    "interaction": "valid interaction",
                    "existing_memories": (),
                    "prompt_version": MEMORY_EXTRACTION_PROMPT_VERSION,
                    **changed,
                }
                with self.assertRaises(ValueError):
                    generator.generate(**arguments)
                self.assertEqual(client.responses.call_count, 0)

    def test_invalid_configuration_is_rejected(self):
        client = FakeClient(response=FakeResponse())
        for model in ("", "   ", None, "line\nbreak", "x" * 201):
            with self.subTest(model=model):
                with self.assertRaises(ValueError):
                    OpenAIMemoryExtractionGenerator(client, model)

    def test_incomplete_empty_or_oversized_response_is_rejected(self):
        cases = (
            FakeResponse(status="incomplete", output_text="{}"),
            FakeResponse(status="failed", output_text="{}"),
            FakeResponse(status=None, output_text="{}"),
            FakeResponse(output_text=""),
            FakeResponse(output_text=None),
            FakeResponse(output_text="x" * 5001),
        )
        for response in cases:
            with self.subTest(response=response):
                generator = OpenAIMemoryExtractionGenerator(
                    FakeClient(response=response), "model"
                )
                with self.assertRaises(MemoryExtractionProviderError):
                    generator.generate(
                        "valid interaction",
                        existing_memories=(),
                        prompt_version=MEMORY_EXTRACTION_PROMPT_VERSION,
                    )

    def test_malformed_structured_output_is_still_rejected_by_our_validator(self):
        generator = OpenAIMemoryExtractionGenerator(
            FakeClient(response=FakeResponse(output_text='{"action":"create"}')),
            "model",
        )

        with self.assertRaises(MemoryExtractionError):
            MemoryExtractionService(generator).propose("valid interaction")

    def test_sdk_error_is_propagated(self):
        failure = RuntimeError("API unavailable")
        generator = OpenAIMemoryExtractionGenerator(
            FakeClient(error=failure),
            "model",
        )

        with self.assertRaises(RuntimeError) as raised:
            generator.generate(
                "valid interaction",
                existing_memories=(),
                prompt_version=MEMORY_EXTRACTION_PROMPT_VERSION,
            )

        self.assertIs(raised.exception, failure)

    def test_environment_requires_configured_model_before_sdk_use(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ValueError, "OPENAI_MEMORY_MODEL"):
                OpenAIMemoryExtractionGenerator.from_environment()


if __name__ == "__main__":
    unittest.main()
