import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from learnova.embedding_pipeline import EmbeddingPipeline


class EmbeddingPipelineTests(unittest.TestCase):
    def test_embedding_device_matches_mps_availability(self):
        for mps_available, expected_device in ((True, "mps"), (False, "cpu")):
            with (
                self.subTest(mps_available=mps_available),
                tempfile.TemporaryDirectory() as folder,
                patch(
                    "learnova.embedding_pipeline.torch.backends.mps.is_available",
                    return_value=mps_available,
                ),
                patch("learnova.embedding_pipeline.HuggingFaceEmbeddings") as embeddings,
                patch.dict(
                    os.environ,
                    {
                        "EMBEDDING_MODEL": "all-MiniLM-L6-v2",
                        "CHUNK_SIZE": "1000",
                        "CHUNK_OVERLAP": "200",
                    },
                ),
            ):
                EmbeddingPipeline(folder, str(Path(folder, "chroma_db")))

                embeddings.assert_called_once_with(
                    model_name="all-MiniLM-L6-v2",
                    model_kwargs={"device": expected_device},
                )

    def test_chunking_with_environment_settings(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("learnova.embedding_pipeline.HuggingFaceEmbeddings"),
            patch.dict(os.environ, {"CHUNK_SIZE": "100", "CHUNK_OVERLAP": "20"}),
        ):
            pipeline = EmbeddingPipeline(folder, str(Path(folder, "chroma_db")))
            Path(folder, "note.md").write_text(
                "# Class notes\n\n" + "A sentence from the class notes. " * 20,
                encoding="utf-8",
            )

            chunks = pipeline.chunk_documents()

            self.assertGreater(len(chunks), 1)
            self.assertTrue(all(len(chunk.page_content) <= 100 for chunk in chunks))
            self.assertTrue(all(chunk.metadata["source"] == "note.md" for chunk in chunks))

    def test_non_numeric_environment_settings_are_rejected(self):
        for setting in ("CHUNK_SIZE", "CHUNK_OVERLAP"):
            with (
                self.subTest(setting=setting),
                tempfile.TemporaryDirectory() as folder,
                patch("learnova.embedding_pipeline.HuggingFaceEmbeddings"),
                patch.dict(
                    os.environ,
                    {"CHUNK_SIZE": "100", "CHUNK_OVERLAP": "20", setting: "invalid"},
                ),
            ):
                with self.assertRaises(ValueError):
                    EmbeddingPipeline(folder, str(Path(folder, "chroma_db")))
