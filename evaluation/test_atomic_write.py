"""Pruebas locales de bloqueos temporales al guardar una evaluación."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from evaluation.run_tutor_comparison import write_json_atomic


class AtomicWriteTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "report.json"
        self.before = '{"count": 1}\n'
        self.path.write_text(self.before, encoding="utf-8")
        self.after = {"count": 2, "text": "sesión"}

    @patch("evaluation.run_tutor_comparison.time.sleep")
    def test_locked_temporary_file_retries_before_replacing(self, sleep):
        write = Path.write_text

        def delayed_write(path, text, **kwargs):
            if not sleep.called:
                raise PermissionError("temporal bloqueado")
            return write(path, text, **kwargs)

        with patch.object(Path, "write_text", autospec=True, side_effect=delayed_write) as save:
            write_json_atomic(self.path, self.after)
        self.assertEqual(save.call_count, 2)
        sleep.assert_called_once_with(0.05)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.after)

    @patch("evaluation.run_tutor_comparison.time.sleep")
    def test_locked_destination_retries_only_replace(self, sleep):
        replace = Path.replace

        def delayed_replace(source, target):
            self.assertEqual(target.read_text(encoding="utf-8"), self.before)
            if sleep.call_count < 2:
                raise PermissionError("destino bloqueado")
            return replace(source, target)

        with (
            patch.object(Path, "write_text", autospec=True, side_effect=Path.write_text) as save,
            patch.object(Path, "replace", autospec=True, side_effect=delayed_replace),
        ):
            write_json_atomic(self.path, self.after)
        save.assert_called_once()
        self.assertEqual(sleep.call_args_list, [call(0.05), call(0.1)])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.after)

    @patch("evaluation.run_tutor_comparison.time.sleep")
    def test_permanent_lock_preserves_old_report_and_propagates_error(self, sleep):
        with patch.object(Path, "replace", side_effect=PermissionError("bloqueado")) as move:
            with self.assertRaises(PermissionError):
                write_json_atomic(self.path, self.after)
        self.assertEqual(move.call_count, 6)
        self.assertEqual(sleep.call_count, 5)
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.before)

    @patch("evaluation.run_tutor_comparison.time.sleep")
    def test_other_errors_are_not_retried(self, sleep):
        with patch.object(Path, "write_text", side_effect=OSError("disco lleno")) as save:
            with self.assertRaises(OSError):
                write_json_atomic(self.path, self.after)
        save.assert_called_once()
        sleep.assert_not_called()
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.before)
