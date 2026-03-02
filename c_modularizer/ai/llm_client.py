from __future__ import annotations

import json
from typing import Dict, List

import requests

from config import INHOUSE_LLM_API_KEY, INHOUSE_LLM_BASE_URL, MODEL_NAME


class LLMClient:
    def group_functions(
        self,
        function_names: List[str],
        call_graph: Dict[str, List[str]],
    ) -> Dict[str, List[str]]:
        payload = {
            "model": MODEL_NAME,
            "messages": [
                {
                    "role": "system",
                    "content": "Group C functions into modules and return JSON only: {module_name:[functions...]}",
                },
                {
                    "role": "user",
                    "content": self._prompt(function_names, call_graph),
                },
            ],
            "temperature": 0,
        }
        headers = {
            "Authorization": f"Bearer {INHOUSE_LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        response = requests.post(INHOUSE_LLM_BASE_URL, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        text = self._extract_content(response.json())
        return self._safe_parse(text, function_names)

    def _prompt(self, function_names: List[str], call_graph: Dict[str, List[str]]) -> str:
        return (
            f"Functions: {json.dumps(function_names)}\n"
            f"Call graph: {json.dumps(call_graph)}\n"
            "Return strict JSON only. Example: {\"module_core\": [\"main\"], \"module_utils\": [\"helper\"]}"
        )

    def _extract_content(self, payload: dict) -> str:
        if isinstance(payload, dict) and payload.get("choices"):
            return payload["choices"][0].get("message", {}).get("content", "")
        return json.dumps(payload)

    def _safe_parse(self, text: str, function_names: List[str]) -> Dict[str, List[str]]:
        cleaned = text.strip()
        if "```" in cleaned:
            parts = [p.strip() for p in cleaned.split("```") if p.strip()]
            cleaned = parts[-1]
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()

        try:
            data = json.loads(cleaned)
        except Exception:
            data = {"module_core": [n for n in function_names if n != "main"]}

        if not isinstance(data, dict):
            return {"module_core": [n for n in function_names if n != "main"]}

        result: Dict[str, List[str]] = {}
        assigned = set()
        valid_names = set(function_names)
        for module, functions in data.items():
            if not isinstance(module, str) or not isinstance(functions, list):
                continue
            filtered = [f for f in functions if isinstance(f, str) and f in valid_names and f != "main"]
            if filtered:
                unique = list(dict.fromkeys(filtered))
                result[module] = unique
                assigned.update(unique)

        remaining = [f for f in function_names if f not in assigned and f != "main"]
        if remaining:
            result.setdefault("module_core", []).extend(remaining)

        if not result:
            result = {"module_core": [n for n in function_names if n != "main"]}
        return result
