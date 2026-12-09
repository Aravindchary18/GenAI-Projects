from __future__ import annotations

import os
import unittest
from unittest.mock import MagicMock, patch

from services.llm_provider import build_local_first_llm


class TestOptionalHostedCareerProvider(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {
                "bharat_akey": "",
                "BHARATCODE_API_KEY": "",
            },
            clear=False,
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_missing_hosted_key_returns_local_ollama_without_constructing_openai(self):
        local_instance = MagicMock(name="local_ollama")
        with (
            patch("services.llm_provider.ChatOllama", return_value=local_instance) as local,
            patch("langchain_openai.ChatOpenAI") as hosted,
        ):
            result = build_local_first_llm(
                ollama_url="http://localhost:11434",
                model="qwen3:4b",
            )

        self.assertIs(result, local_instance)
        hosted.assert_not_called()
        local.assert_called_once_with(
            model="qwen3:4b",
            base_url="http://localhost:11434",
            temperature=0,
            validate_model_on_init=False,
            reasoning=False,
            num_predict=768,
            num_ctx=8192,
            timeout=180,
        )

    def test_hosted_key_adds_optional_fallback_without_replacing_local_primary(self):
        os.environ["BHARATCODE_API_KEY"] = "test-hosted-key"
        local_instance = MagicMock(name="local_ollama")
        hosted_instance = MagicMock(name="hosted_fallback")
        with (
            patch("services.llm_provider.ChatOllama", return_value=local_instance),
            patch("langchain_openai.ChatOpenAI", return_value=hosted_instance) as hosted,
        ):
            result = build_local_first_llm(ollama_url="http://ollama:11434")

        hosted.assert_called_once_with(
            model="qwen-3.8-27b",
            api_key="test-hosted-key",
            base_url="https://bharatcode.ai/api/model/v1",
            temperature=0,
            timeout=180,
            max_retries=0,
        )
        local_instance.with_fallbacks.assert_called_once_with([hosted_instance])
        self.assertIs(result, local_instance.with_fallbacks.return_value)

    def test_blank_primary_key_falls_back_to_supported_alias(self):
        os.environ["bharat_akey"] = ""
        os.environ["BHARATCODE_API_KEY"] = "test-alias-key"
        local_instance = MagicMock(name="local_ollama")
        hosted_instance = MagicMock(name="hosted_fallback")
        with (
            patch("services.llm_provider.ChatOllama", return_value=local_instance),
            patch("langchain_openai.ChatOpenAI", return_value=hosted_instance) as hosted,
        ):
            build_local_first_llm(ollama_url="http://localhost:11434")
        hosted.assert_called_once()
        self.assertEqual(hosted.call_args.kwargs["api_key"], "test-alias-key")


if __name__ == "__main__":
    unittest.main()
