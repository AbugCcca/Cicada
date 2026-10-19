"""Release tests are offline; no GitHub account or remote writes are used."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import package_release as release
import github_upload as upload


class ReleaseTests(unittest.TestCase):
    def fixture(self, root):
        for relative in ('README.md', 'README.zh-CN.md', '.env.example', 'frontend/app/page.tsx',
                         'frontend/package-lock.json', 'backend/app/main.py',
                         'examples/course.pdf', 'data/user.pdf', 'data/study.sqlite3',
                         '.env', 'backend/.env.production', 'frontend/.env.local',
                         'voices.json', 'backend/voices.json', 'frontend/node_modules/a.js',
                         'backend/.venv/a.py', 'frontend/.next/cache', '.git/config',
                         'frontend/app/private.pem', 'frontend/app/a.tsbuildinfo'):
            file = root / relative;file.parent.mkdir(parents=True, exist_ok=True);file.write_text('sample')

    def test_archive_contains_source_and_excludes_private_runtime_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source';root.mkdir();self.fixture(root)
            archive = Path(directory) / 'source.zip';release.package(archive, root)
            with zipfile.ZipFile(archive) as package:
                names = package.namelist()
                self.assertIsNone(package.testzip())
                self.assertIn('cicada-app/.env.example', names)
                self.assertIn('cicada-app/README.zh-CN.md', names)
                self.assertIn('cicada-app/frontend/package-lock.json', names)
                self.assertIn('cicada-app/examples/course.pdf', names)
                manifest = json.loads(package.read('cicada-app/RELEASE-MANIFEST.json'))
                self.assertEqual(len(manifest['files']), 7)
                for name in names:
                    self.assertNotIn('/data/', name)
                    self.assertNotIn('/node_modules/', name)
                    self.assertNotIn('/.git/', name)
                    self.assertNotIn('/.venv/', name)
                    self.assertNotIn('/.next/', name)
                    self.assertFalse(name.endswith(('voices.json', '.pem', '.tsbuildinfo', '.env.local', '.env.production')))
                self.assertNotIn('cicada-app/.env', names)

    def test_secret_in_source_blocks_release_without_printing_secret(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory);(root / 'README.md').write_text('sk-' + 'a' * 50)
            with self.assertRaises(ValueError) as caught:
                release.copy_source(root / 'output', root)
            self.assertIn('README.md', str(caught.exception));self.assertNotIn('a' * 50, str(caught.exception))

    def test_symlink_cannot_leak_external_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'source';root.mkdir();outside=Path(directory)/'private';outside.write_text('private')
            (root/'README.md').symlink_to(outside)
            with self.assertRaises(ValueError):release.copy_source(Path(directory)/'output',root)

    def test_dry_run_creates_local_commit_without_auth_or_push(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'README.md').write_text('safe');(root/'.gitignore').write_text('.github-upload/\n')
            with patch.object(upload,'ROOT',root),patch.object(upload,'copy_source',lambda dest:release.copy_source(dest,root)),patch.object(sys,'argv',['github_upload.py','--dry-run']):
                upload.main()
            copies=list((root/'.github-upload').glob('source-*'));self.assertEqual(len(copies),1)
            commit=subprocess.check_output(['git','log','-1','--format=%s'],cwd=copies[0],text=True)
            self.assertIn('local Qwen3',commit)
            remotes=subprocess.check_output(['git','remote'],cwd=copies[0],text=True);self.assertEqual(remotes,'')
            self.assertFalse((root/'.git').exists())


    def test_update_preserves_history_and_remote_only_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'; source.mkdir()
            checkout = root / 'checkout'; checkout.mkdir()
            (source / 'README.md').write_text('latest version')
            (checkout / 'README.md').write_text('previous version')
            (checkout / 'custom-note.md').write_text('remote user note')
            upload.initialize(checkout, 'Test', 'test@example.invalid')
            previous = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=checkout, text=True).strip()
            upload.overlay(source, checkout)
            self.assertTrue(upload.commit(checkout, 'Test', 'test@example.invalid'))
            parent = subprocess.check_output(['git', 'rev-parse', 'HEAD^'], cwd=checkout, text=True).strip()
            self.assertEqual(parent, previous)
            self.assertEqual((checkout / 'custom-note.md').read_text(), 'remote user note')
            self.assertEqual((checkout / 'README.md').read_text(), 'latest version')
            self.assertFalse(upload.commit(checkout, 'Test', 'test@example.invalid'))

    def test_update_rejects_remote_symlink_before_any_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'; source.mkdir()
            checkout = root / 'checkout'; checkout.mkdir()
            outside = root / 'outside'; outside.write_text('private')
            (source / 'README.md').write_text('latest')
            (checkout / 'README.md').symlink_to(outside)
            with self.assertRaises(ValueError):
                upload.overlay(source, checkout)
            self.assertEqual(outside.read_text(), 'private')


if __name__=='__main__':unittest.main()
