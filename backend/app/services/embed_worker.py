"""Processus CPU isolé, sans accès réseau ni dépendance à FastAPI."""
import json
import sys

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from rag_model import MODEL_DIR


def main():
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    model = ort.InferenceSession(str(MODEL_DIR / "model_quint8_avx2.onnx"), options,
                                 providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=128, stride=16)

    def encode(text):
        first = tokenizer.encode(text)
        vectors = []
        for span in [first, *first.overflowing]:
            inputs = {key: np.asarray([value], dtype=np.int64) for key, value in (
                ("input_ids", span.ids), ("attention_mask", span.attention_mask),
                ("token_type_ids", span.type_ids))}
            vectors.append(model.run(None, inputs)[0][0].mean(axis=0))
        vector = np.mean(vectors, axis=0)
        return (vector / np.linalg.norm(vector)).tolist()

    for line in sys.stdin:
        print(json.dumps([encode(value) for value in json.loads(line)], allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
