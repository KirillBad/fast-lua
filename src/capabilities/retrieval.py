import numpy
import onnxruntime
from tokenizers import Tokenizer
from src.evals.snippets import snippets_list
from src.workflow.states import CaseExampleState


class CaseRetrieval:
    def __init__(self) -> None:
        self.tokenizer = Tokenizer.from_file("embedding_model/tokenizer.json")
        self.session = onnxruntime.InferenceSession(
            "embedding_model/model.onnx", providers=["CPUExecutionProvider"]
        )
        self.cases = snippets_list
        self.corpus_embeddings = None

    def load_embeddings(self) -> None:
        self.corpus_embeddings = numpy.array(
            [self._get_embedding(case.inputs.prompt) for case in self.cases]
        )

    def _get_embedding(self, text) -> numpy.ndarray:
        encoding = self.tokenizer.encode(text)
        model_output = self.session.run(
            None,
            {
                "input_ids": [encoding.ids],
                "attention_mask": [encoding.attention_mask],
                "token_type_ids": [encoding.type_ids],
            },
        )[0]
        vector = model_output.mean(axis=1)[0]
        return vector / (numpy.linalg.norm(vector) + 1e-9)

    def retriev_example(self, query: str) -> CaseExampleState | None:
        if self.corpus_embeddings is None:
            self.load_embeddings()

        query_vector = self._get_embedding(f"query: {query}")
        similarities = self.corpus_embeddings @ query_vector
        max_similarity = numpy.max(similarities)

        if max_similarity < 0.4:
            return

        return CaseExampleState(
            prompt=self.cases[numpy.argmax(similarities)].inputs.prompt,
            output=self.cases[numpy.argmax(similarities)].expected_output,
        )


case_retrieval = CaseRetrieval()
