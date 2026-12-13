# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Dockerfile formatting regressions; no Docker, SDK, compiler or guest."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('dockerfile_markers', ROOT / 'scripts/tests/dockerfile-markers.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class DockerfileMarkers(unittest.TestCase):
    def test_valid_multiline_shell_json_and_heredoc_patch_data(self):
        text = ('# syntax=docker/dockerfile:1\nFROM scratch\n'
                'RUN echo "<<FAKE" && echo \\hi \\\n    && true\n'
                'RUN ["echo", "<<FAKE"]\n'
                "RUN cat <<'PATCH' && cat <<-SECOND\n+ added\n- removed\n+RUN echo patch data\n+make\n+&& patch data\n+-DFOO\n+# comment\n-COPY a b\nPATCH\n\t+ data\n\tSECOND\n"
                'COPY <<FILE /file\n- contents\nFILE\n')
        self.assertEqual(guard.check(text), [])

    def test_continued_heredoc_and_alternate_escape(self):
        text = '# escape=`\nFROM scratch\nRUN cat `\n    <<"EOF"\n+ data\nEOF\n'
        self.assertEqual(guard.check(text), [])

    def test_stray_prefixes_are_rejected_after_heredoc_and_in_continuations(self):
        text = 'FROM scratch\nRUN cat <<EOF\n+ data\nEOF\n+ RUN wrong\nRUN true \\\n- && wrong\n'
        self.assertEqual(guard.check(text), [(5, 'stray unified-diff prefix'), (7, 'stray unified-diff prefix')])

    def test_compact_plus_prefixes_are_rejected_in_continuations(self):
        for line in ('+make', '    +&& b', '\t+-DFOO', '+# comment'):
            with self.subTest(line=line):
                text = 'FROM scratch\nRUN true \\\n' + line + '\n'
                self.assertEqual(guard.check(text), [(3, 'stray unified-diff prefix')])

    def test_instruction_prefixes_without_spaces_are_rejected(self):
        for line in ('+RUN echo wrong', '-COPY a b', '+FROM scratch', '    -run true'):
            with self.subTest(line=line):
                self.assertEqual(guard.check('FROM scratch\n' + line + '\n'),
                                 [(2, 'stray unified-diff prefix')])

    def test_buildkit_mount_options_are_allowed_with_and_without_indentation(self):
        text = ('FROM scratch\nRUN \\\n'
                '--mount=type=cache,target=/cache \\\n'
                '    --mount=type=bind,target=/src \\\n'
                '    true\n')
        self.assertEqual(guard.check(text), [])

    def test_continued_shell_short_options_are_allowed(self):
        text = ('FROM scratch\nRUN cmake \\\n'
                '    -DCMAKE_BUILD_TYPE=Release \\\n'
                '    -GNinja\n'
                'RUN configure \\\n'
                '    -opensource \\\n'
                '    -I/include \\\n'
                '    -L/lib\n')
        self.assertEqual(guard.check(text), [])

    def test_compact_prefix_is_rejected_after_heredoc(self):
        text = 'FROM scratch\nRUN cat <<EOF\n+RUN patch data\nEOF\n-RUN wrong\n'
        self.assertEqual(guard.check(text), [(5, 'stray unified-diff prefix')])

    def test_conflict_markers_are_rejected_even_inside_heredocs(self):
        for marker in ('<<<<<<< branch', '=======', '>>>>>>> branch', '||||||| base'):
            with self.subTest(marker=marker):
                self.assertEqual(guard.check('RUN cat <<EOF\n'+marker+'\nEOF\n'), [(2, 'merge conflict marker')])

    def test_an_unterminated_heredoc_cannot_hide_later_lines(self):
        self.assertIn('unterminated heredoc', guard.check('RUN cat <<EOF\n+ body\n')[-1][1])

    def test_cli_fails_on_nested_dockerfile_variants(self):
        for prefix in ('+ RUN wrong', '+RUN wrong', '-COPY a b', '+FROM scratch'):
            with self.subTest(prefix=prefix), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / 'docker/qt5/android/Dockerfile-debug'
                path.parent.mkdir(parents=True)
                path.write_text('FROM scratch\n' + prefix + '\n')
                self.assertEqual(guard.main(['--root', str(root)]), 1)


if __name__ == '__main__':
    unittest.main()
