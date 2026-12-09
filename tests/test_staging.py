import os
import tempfile
import unittest
from unittest.mock import patch
from prime_knowledge.staging import create_staging_app

class StagingTests(unittest.TestCase):
    def test_reject_relative_data(self):
        with patch.dict(os.environ, {"PKI_DATA_DIR":"relative"}, clear=True):
            with self.assertRaises(ValueError):
                create_staging_app()

    def test_reject_empty_key(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"PKI_DATA_DIR":directory,"GEMINI_API_KEY":""}, clear=True):
                with self.assertRaises(ValueError):
                    create_staging_app()

    def test_reject_invalid_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"PKI_DATA_DIR":directory,"GEMINI_API_KEY":"synthetic","PKI_MIN_SCORE":"nan"}, clear=True):
                with self.assertRaises(ValueError):
                    create_staging_app()
