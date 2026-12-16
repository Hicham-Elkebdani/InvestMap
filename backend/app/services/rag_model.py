from pathlib import Path

REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
MODEL_DIR = Path(__file__).resolve().parents[3] / ".rag-models" / REVISION
MODEL_ID = "multilingual-minilm-avx2-mean-v1@" + REVISION
DIM = 384
