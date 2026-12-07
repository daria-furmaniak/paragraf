"""Embedding providers. Every provider returns one vector per input text."""

import time
from typing import Literal, Protocol

import httpx

InputType = Literal["document", "query"]

VOYAGE_URL = "https://ai.mongodb.com/v1/embeddings"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class EmbeddingProvider(Protocol):
    model: str
    dimensions: int

    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]: ...


class VoyageEmbeddingProvider:
    def __init__(
        self,
        api_key: str,
        model: str = "voyage-4",
        dimensions: int = 1024,
        batch_size: int = 64,
        max_retries: int = 8,
    ) -> None:
        self.model = model
        self.dimensions = dimensions
        self._batch_size = batch_size
        self._max_retries = max_retries
        self._client = httpx.Client(
            timeout=60,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i : i + self._batch_size]
            data = self._post_with_retry(
                {
                    "input": batch,
                    "model": self.model,
                    "input_type": input_type,
                    "output_dimension": self.dimensions,
                }
            )
            vectors.extend(item["embedding"] for item in sorted(data, key=lambda d: d["index"]))
            print(f"  embedded {min(i + self._batch_size, len(texts))}/{len(texts)}")
        return vectors

    def _post_with_retry(self, payload: dict) -> list[dict]:
        for attempt in range(self._max_retries + 1):
            response = self._client.post(VOYAGE_URL, json=payload)
            if response.status_code not in RETRY_STATUSES or attempt == self._max_retries:
                response.raise_for_status()
                return response.json()["data"]

            retry_after = response.headers.get("retry-after")
            delay = float(retry_after) if retry_after else min(5 * 2**attempt, 60)
            print(f"  HTTP {response.status_code}, retrying in {delay:.0f}s")
            time.sleep(delay)
        raise RuntimeError("unreachable")
