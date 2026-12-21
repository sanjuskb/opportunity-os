"""Worker-facing ML embedding adapter for canonical 384-dim all-MiniLM-L6-v2 vectors."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import threading
from array import array
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

from app.repositories.embeddings import CANONICAL_MODEL_ID, CANONICAL_VECTOR_DIM

CANONICAL_FINETUNED_VERSION = "1.0.0-nexteras-v1"
CANONICAL_PRETRAINED_VERSION = "1.0.0-pretrained"
DEFAULT_MAX_BATCH_SIZE = 64
_ZERO_NORM_EPSILON = 1e-12
_BUNDLED_ONNX_DIR = Path(__file__).resolve().parent / "models" / "minilm-nexteras-v1"
_SHARED_ADAPTER_LOCK = threading.Lock()
_SHARED_ADAPTER: CanonicalEmbeddingAdapter | None = None


class EmbeddingSubsystemUnavailableError(RuntimeError):
    """Raised when no ML embedding backend is available or provenance cannot be verified."""


class TextEncoderBackend(Protocol):
    """Minimal inference protocol compatible with origin/ml SemanticMatcher."""

    def encode(self, texts: Sequence[str]) -> Any: ...


@dataclass(frozen=True)
class CanonicalEmbeddingOutput:
    """Validated 384-dim float32 L2-normalized embedding batch with verified model metadata."""

    vectors: list[list[float]]
    model_id: str
    model_version: str
    dimension: int = CANONICAL_VECTOR_DIM


def _to_float32_normalized(raw_vector: Any, *, row_index: int) -> list[float]:
    """Validate dimension, finiteness, and non-zero norm; return float32 L2-normalized list."""
    seq = raw_vector.tolist() if hasattr(raw_vector, "tolist") else raw_vector

    if isinstance(seq, (str, bytes)) or not isinstance(seq, Sequence):
        raise ValueError(f"Embedding output at index {row_index} must be a numeric sequence.")
    if len(seq) != CANONICAL_VECTOR_DIM:
        raise ValueError(
            f"Expected {CANONICAL_VECTOR_DIM}-dimensional embedding at index {row_index}, "
            f"got {len(seq)}."
        )

    values: list[float] = []
    sq_sum = 0.0
    for col_idx, item in enumerate(seq):
        if isinstance(item, bool):
            raise ValueError(
                f"Embedding element at ({row_index}, {col_idx}) must be float, not bool."
            )
        val = float(item)
        if not math.isfinite(val):
            raise ValueError(f"Embedding element at ({row_index}, {col_idx}) must be finite.")
        values.append(val)
        sq_sum += val * val

    norm = math.sqrt(sq_sum)
    if norm <= _ZERO_NORM_EPSILON:
        raise ValueError(f"Embedding vector at index {row_index} has zero norm.")

    # Normalize and cast to IEEE 754 float32 precision without requiring numpy.
    f32 = array("f", (val / norm for val in values))
    return [float(x) for x in f32]


class CanonicalEmbeddingAdapter:
    """Lazy, worker-only adapter producing validated 384-dim all-MiniLM-L6-v2 embeddings.

    Prefers `ml.src.matching.semantic_matcher.SemanticMatcher` (registry-resolved
    checkpoint vs pretrained fallback) and falls back to `sentence_transformers.SentenceTransformer`
    explicitly labeled as `1.0.0-pretrained`. Never loads models at import time.
    """

    def __init__(
        self,
        *,
        model_id: str = CANONICAL_MODEL_ID,
        model_version: str | None = None,
        device: str = "cpu",
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
        cpu_threads: int | None = None,
        encoder_override: TextEncoderBackend | None = None,
        allow_subprocess_bridge: bool = False,
        prefer_onnx: bool = False,
    ) -> None:
        if max_batch_size < 1:
            raise ValueError("max_batch_size must be at least 1.")
        if cpu_threads is not None and cpu_threads < 1:
            raise ValueError("cpu_threads must be at least 1.")
        self.model_id = model_id
        self._explicit_model_version = model_version
        self.device = device
        self.max_batch_size = max_batch_size
        self.cpu_threads = cpu_threads
        self._encoder_override = encoder_override
        self._allow_subprocess_bridge = allow_subprocess_bridge
        self.prefer_onnx = prefer_onnx
        self._backend: TextEncoderBackend | None = encoder_override
        self._resolved_version: str | None = None
        self._init_lock = threading.Lock()

    def _configure_torch_threads(self) -> None:
        """Set OMP/MKL env vars and apply torch.set_num_threads() before backend construction."""
        if self.cpu_threads is None:
            return
        os.environ.setdefault("OMP_NUM_THREADS", str(self.cpu_threads))
        os.environ.setdefault("MKL_NUM_THREADS", str(self.cpu_threads))
        try:
            import torch
        except ImportError:
            return
        if hasattr(torch, "set_num_threads"):
            torch.set_num_threads(self.cpu_threads)

    @property
    def resolved_model_version(self) -> str | None:
        """Return the verified model version once the backend has been resolved."""
        return self._resolved_version

    def ensure_loaded(self) -> tuple[str, str]:
        """Lazily initialize the canonical backend and verify provenance without inference.

        Thread-safe: concurrent calls share one lock and never initialize duplicate models.
        """
        if self._backend is not None and self._resolved_version is not None:
            return self.model_id, self._resolved_version
        with self._init_lock:
            _, resolved_version = self._resolve_backend()
            return self.model_id, resolved_version

    def _resolve_override_version(self, backend: TextEncoderBackend) -> str:
        if self._explicit_model_version is not None:
            cleaned = self._explicit_model_version.strip()
            if not cleaned:
                raise EmbeddingSubsystemUnavailableError(
                    "Explicit model_version must not be empty."
                )
            return cleaned

        flag = getattr(backend, "using_finetuned_checkpoint", None)
        if isinstance(flag, bool):
            return CANONICAL_FINETUNED_VERSION if flag else CANONICAL_PRETRAINED_VERSION

        attr_ver = getattr(backend, "model_version", None)
        if isinstance(attr_ver, str) and attr_ver.strip():
            return attr_ver.strip()

        raise EmbeddingSubsystemUnavailableError(
            "Unable to verify model version provenance for injected encoder."
        )

    def _resolve_backend(self) -> tuple[TextEncoderBackend, str]:
        if self._backend is not None:
            if self._resolved_version is None:
                self._resolved_version = self._resolve_override_version(self._backend)
            return self._backend, self._resolved_version

        # 0. When prefer_onnx=True (API & slim worker deployments), prefer verified bundled ONNX bi-encoder
        if self.prefer_onnx and self.model_id == CANONICAL_MODEL_ID:
            onnx_backend = _try_load_onnx_backend(cpu_threads=self.cpu_threads)
            if onnx_backend is not None:
                self._backend = onnx_backend
                self._resolved_version = onnx_backend.model_version
                return self._backend, self._resolved_version

        # 1. Prefer origin/ml SemanticMatcher when sentence_transformers or test double is available
        import sys

        if (
            "ml.src.matching.semantic_matcher" in sys.modules
            or _safe_module_available("sentence_transformers")
        ):
            self._configure_torch_threads()
            try:
                from ml.src.matching.semantic_matcher import SemanticMatcher

                matcher = SemanticMatcher(device=self.device)
                flag = getattr(matcher, "using_finetuned_checkpoint", None)
                if not isinstance(flag, bool):
                    raise EmbeddingSubsystemUnavailableError(
                        "Unable to verify SemanticMatcher checkpoint provenance."
                    )
                resolved_version = (
                    CANONICAL_FINETUNED_VERSION if flag else CANONICAL_PRETRAINED_VERSION
                )
                backend = cast(TextEncoderBackend, matcher)
                self._backend = backend
                self._resolved_version = resolved_version
                return backend, resolved_version
            except ImportError:
                pass
            except EmbeddingSubsystemUnavailableError:
                raise
            except Exception as exc:
                raise EmbeddingSubsystemUnavailableError(
                    "Failed to initialize canonical SemanticMatcher backend."
                ) from exc

        # 2. Verified bundled ONNX MiniLM runtime (zero PyTorch required)
        if (
            not self.prefer_onnx
            and self.model_id == CANONICAL_MODEL_ID
            and "sentence_transformers" not in sys.modules
        ):
            onnx_backend = _try_load_onnx_backend(cpu_threads=self.cpu_threads)
            if onnx_backend is not None:
                self._backend = onnx_backend
                self._resolved_version = onnx_backend.model_version
                return self._backend, self._resolved_version

        # 3. Direct SentenceTransformer fallback: explicitly pretrained provenance only
        if self.model_id != CANONICAL_MODEL_ID:
            raise EmbeddingSubsystemUnavailableError(
                "Direct SentenceTransformer fallback only supports the canonical MiniLM model ID."
            )
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self.model_id, device=self.device)
            self._backend = _SentenceTransformerBackend(model)
            self._resolved_version = CANONICAL_PRETRAINED_VERSION
            return self._backend, self._resolved_version
        except ImportError as exc:
            if self._allow_subprocess_bridge:
                bridge = _find_ml_venv_bridge()
                if bridge is not None:
                    self._backend = bridge
                    self._resolved_version = bridge.model_version
                    return self._backend, self._resolved_version
            raise EmbeddingSubsystemUnavailableError(
                "No ML embedding backend is installed in this runtime."
            ) from exc
        except Exception as exc:
            raise EmbeddingSubsystemUnavailableError(
                "Failed to initialize SentenceTransformer embedding backend."
            ) from exc

    def embed_texts(self, texts: Sequence[str]) -> CanonicalEmbeddingOutput:
        """Encode a validated batch of canonical texts into 384-dim float32 unit vectors."""
        if texts is None or isinstance(texts, (str, bytes)):
            raise ValueError("texts must be a non-empty sequence of strings.")
        text_list = list(texts)
        if not text_list:
            raise ValueError("texts batch must not be empty.")
        if len(text_list) > self.max_batch_size:
            raise ValueError(
                f"Batch size {len(text_list)} exceeds max_batch_size={self.max_batch_size}."
            )

        cleaned: list[str] = []
        for idx, text in enumerate(text_list):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"Input text at index {idx} must be a non-empty string.")
            cleaned.append(text)

        self.ensure_loaded()
        backend, resolved_version = self._resolve_backend()
        try:
            raw_outputs = backend.encode(cleaned)
        except EmbeddingSubsystemUnavailableError:
            raise
        except Exception as exc:
            raise EmbeddingSubsystemUnavailableError(
                "Embedding inference failed in backend."
            ) from exc

        raw_rows = raw_outputs.tolist() if hasattr(raw_outputs, "tolist") else list(raw_outputs)

        if len(raw_rows) != len(cleaned):
            raise ValueError(
                f"Embedding backend returned {len(raw_rows)} vectors for {len(cleaned)} inputs."
            )

        vectors = [_to_float32_normalized(row, row_index=idx) for idx, row in enumerate(raw_rows)]
        return CanonicalEmbeddingOutput(
            vectors=vectors,
            model_id=self.model_id,
            model_version=resolved_version,
            dimension=CANONICAL_VECTOR_DIM,
        )

    def embed_one(self, text: str) -> tuple[list[float], str, str]:
        """Convenience wrapper encoding one canonical text -> (vector_384, model_id, model_version)."""
        result = self.embed_texts([text])
        return result.vectors[0], result.model_id, result.model_version


class _SentenceTransformerBackend:
    """Thin wrapper normalizing SentenceTransformer.encode kwargs."""

    def __init__(self, model: Any) -> None:
        self._model = model

    def encode(self, texts: Sequence[str]) -> Any:
        return self._model.encode(
            list(texts),
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )


class _SubprocessMLVenvBackend:
    """Local dev subprocess bridge to ml/.venv when API venv lacks torch/sentence-transformers."""

    def __init__(self, python_exe: str, repo_root: str) -> None:
        self._python_exe = python_exe
        self._repo_root = repo_root
        self._cache: dict[str, list[float]] = {}
        ckpt_dir = os.path.join(repo_root, "ml", "artifacts", "minilm-nexteras-v1")
        self.model_version = (
            CANONICAL_FINETUNED_VERSION if os.path.isdir(ckpt_dir) else CANONICAL_PRETRAINED_VERSION
        )

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        import json
        import subprocess

        text_list = list(texts)
        missing = [t for t in dict.fromkeys(text_list) if t not in self._cache]
        if missing:
            script = (
                "import json, sys; "
                "from ml.src.matching.semantic_matcher import SemanticMatcher; "
                "payload = json.loads(sys.stdin.read()); "
                "vec = SemanticMatcher(device='cpu').encode(payload); "
                "print(json.dumps(vec.tolist()))"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = self._repo_root
            env.setdefault("HF_HUB_OFFLINE", "1")
            proc = subprocess.run(
                [self._python_exe, "-c", script],
                input=json.dumps(missing),
                capture_output=True,
                text=True,
                cwd=self._repo_root,
                env=env,
                timeout=120,
                check=True,
            )
            encoded = list(json.loads(proc.stdout.strip().splitlines()[-1]))
            for k, v in zip(missing, encoded, strict=True):
                if len(self._cache) >= 256:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[k] = [float(x) for x in v]
        return [list(self._cache[t]) for t in text_list]


def _find_ml_venv_bridge() -> _SubprocessMLVenvBackend | None:
    repo_root = Path(__file__).resolve().parents[4]
    for rel in ("ml/.venv/Scripts/python.exe", "ml/.venv/bin/python"):
        candidate = repo_root / rel
        if candidate.is_file():
            return _SubprocessMLVenvBackend(str(candidate), str(repo_root))
    return None


class _OnnxMiniLMBackend:
    """Zero-PyTorch CPU bi-encoder using verified exported all-MiniLM-L6-v2 ONNX artifact."""

    def __init__(
        self,
        *,
        onnx_path: Path,
        tokenizer_path: Path,
        model_version: str,
        cpu_threads: int | None = None,
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        sess_opts = ort.SessionOptions()
        if cpu_threads is not None and cpu_threads >= 1:
            sess_opts.intra_op_num_threads = cpu_threads
            sess_opts.inter_op_num_threads = 1
        self._session = ort.InferenceSession(
            str(onnx_path),
            sess_options=sess_opts,
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {inp.name for inp in self._session.get_inputs()}
        tok = Tokenizer.from_file(str(tokenizer_path))
        tok.enable_truncation(max_length=384)
        pad_id = tok.token_to_id("[PAD]")
        tok.enable_padding(pad_id=pad_id if pad_id is not None else 0, pad_token="[PAD]")
        self._tokenizer = tok
        self.model_version = model_version
        self.using_finetuned_checkpoint = model_version == CANONICAL_FINETUNED_VERSION

    def encode(self, texts: Sequence[str]) -> Any:
        import numpy as np

        encoded = self._tokenizer.encode_batch(list(texts))
        input_ids = np.asarray([e.ids for e in encoded], dtype=np.int64)
        attention_mask = np.asarray([e.attention_mask for e in encoded], dtype=np.int64)
        token_type_ids = np.asarray([e.type_ids for e in encoded], dtype=np.int64)
        feeds: dict[str, Any] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if "token_type_ids" in self._input_names:
            feeds["token_type_ids"] = token_type_ids
        outputs = self._session.run(None, feeds)
        vecs = np.asarray(outputs[0], dtype=np.float32)
        if vecs.ndim == 3:
            mask = attention_mask[..., None].astype(np.float32)
            pooled = (vecs * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            return pooled / np.clip(norms, 1e-12, None)
        return vecs


def _safe_module_available(name: str) -> bool:
    import sys

    if name in sys.modules:
        return True
    try:
        return importlib.util.find_spec(name) is not None
    except ValueError:
        return False


def _try_load_onnx_backend(*, cpu_threads: int | None = None) -> _OnnxMiniLMBackend | None:
    if (
        not _safe_module_available("onnxruntime")
        or not _safe_module_available("tokenizers")
        or not _safe_module_available("numpy")
    ):
        return None
    onnx_path = _BUNDLED_ONNX_DIR / "model.onnx"
    tokenizer_path = _BUNDLED_ONNX_DIR / "tokenizer.json"
    manifest_path = _BUNDLED_ONNX_DIR / "manifest.json"
    if not onnx_path.is_file() or not tokenizer_path.is_file():
        return None

    model_version = CANONICAL_FINETUNED_VERSION
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            expected_sha = str(manifest.get("onnx_sha256") or "").strip().lower()
            if expected_sha:
                actual_sha = hashlib.sha256(onnx_path.read_bytes()).hexdigest().lower()
                if actual_sha != expected_sha:
                    raise EmbeddingSubsystemUnavailableError(
                        "ONNX checkpoint SHA-256 verification failed."
                    )
            mv = str(manifest.get("model_version") or "").strip()
            if mv:
                model_version = mv
        except EmbeddingSubsystemUnavailableError:
            raise
        except Exception:
            return None

    try:
        return _OnnxMiniLMBackend(
            onnx_path=onnx_path,
            tokenizer_path=tokenizer_path,
            model_version=model_version,
            cpu_threads=cpu_threads,
        )
    except Exception:
        return None


def get_shared_embedding_adapter(*, cpu_threads: int | None = None) -> CanonicalEmbeddingAdapter:
    """Return a lazy process-wide ONNX-preferring embedding adapter."""
    global _SHARED_ADAPTER
    if _SHARED_ADAPTER is None:
        with _SHARED_ADAPTER_LOCK:
            if _SHARED_ADAPTER is None:
                _SHARED_ADAPTER = CanonicalEmbeddingAdapter(
                    cpu_threads=cpu_threads,
                    prefer_onnx=True,
                )
    return _SHARED_ADAPTER
