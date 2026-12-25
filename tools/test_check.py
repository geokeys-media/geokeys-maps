#!/usr/bin/env python3
"""Tests for check.py. Each one plants a fake problem in a temporary folder.

    python3 tools/test_check.py

The fake keys are joined from pieces, so this file never holds anything that looks like a real one.
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check  # noqa: E402

R = "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8s9T0"
FAKE_SECRETS = {
    "Mapbox public": "pk." + "eyJ" + R[:30] + "." + R[:22],
    "Mapbox secret": "sk." + "eyJ" + R[:30] + "." + R[:22],
    "GitHub classic": "gh" + "p_" + R[:36],
    "GitHub fine-grained": "github" + "_pat_" + R[:30],
    "OpenAI": "sk" + "-proj-" + R,
    "OpenAI old": "sk" + "-" + R,
    "Anthropic": "sk" + "-ant-" + "api03-" + R,
    "Google": "AI" + "za" + R[:35],
    "AWS id": "AK" + "IA" + "ABCDEFGH12345678",
    "AWS secret": "aws_" + "secret_access_key = " + R[:40],
    "Resend": "re" + "_" + R[:8] + "_" + R[:24],
    "Private key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "Private key, plain": "-----BEGIN " + "PRIVATE KEY-----",
    "Key without quotes": "API_" + "KEY=" + R[:24],
    "Password in YAML": "pass" + "word: " + R[:24],
    "Bearer token": "Authorization: Bea" + "rer " + R[:32],
    "Password in code": "pass" + "word = '" + R[:24] + "'",
}
FAKE_EMAIL = "someone" + "@" + "realplace.co.za"
FAKE_HOME = "/" + "Users/thabo/Desktop/map.csv"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


class CheckTest(unittest.TestCase):
    def setUp(self):
        # Git sets these when it runs a hook. Left on, they would point the tests at the real repo.
        self.saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("GIT_")}
        self.root = Path(tempfile.mkdtemp(prefix="check-test-"))
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@users.noreply.github.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "no-hooks")
        self.write(".gitignore", "tools/blocklist.local.txt\nignored/\n")
        self.write("README.md", "# Hello\n\n[data](videos/one/data/a.csv)\n")
        self.write("videos/one/README.md", "[sources](SOURCES.md) and [home](../../README.md#hello)\n")
        self.write("videos/one/SOURCES.md", "A source.\n")
        self.write("videos/one/data/a.csv", 'id,name\n1,"Durban, KZN"\n2,"two\nlines"\n')

    def tearDown(self):
        shutil.rmtree(self.root)
        os.environ.update(self.saved)

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def commit(self, message="a change"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = check.main(["--root", str(self.root)])
        return code, out.getvalue()

    def caught(self, rule, text=""):
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        lines = [s for s in out.splitlines() if s.startswith(f"FAIL [{rule}]") and text in s]
        self.assertTrue(lines, f"no [{rule}] with {text!r} in:\n{out}")
        return out

    def passes(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        return out

    # ---- a clean repo ----
    def test_clean_repo_passes(self):
        self.passes()
        self.commit()
        self.assertIn("1 commits", self.passes())

    def test_ordinary_text_is_not_flagged(self):
        self.write("notes.md", "Tag @geokeys70. See https://www.tiktok.com/@geokeys70/video/1 and logo@2x.png\n"
                               "Write to hello@example.com or noreply@anthropic.com. Use /home/user/map or ~/maps.\n"
                               "https://www.gov.za/home/page and risk-based-approach-to-planning-2024-report\n")
        self.passes()

    # ---- secrets ----
    def test_every_secret_type(self):
        for name, secret in FAKE_SECRETS.items():
            with self.subTest(name):
                self.write("map.py", f"x = 1\n{secret}\n")
                out = self.caught("secrets", "map.py:2")
                self.assertNotIn(secret[8:], out, "the secret was printed")
        self.write("map.py", "x = 1\n")
        self.passes()

    def test_secret_in_utf16_file(self):
        self.write("a.txt", FAKE_SECRETS["GitHub classic"].encode("utf-16"))
        self.caught("secrets")

    def test_private_file_names(self):
        self.write(f"{FAKE_EMAIL}.txt", "x")
        self.write(FAKE_SECRETS["GitHub classic"] + ".txt", "x")
        self.assertNotIn(FAKE_EMAIL, self.caught("email", "file name"))
        self.assertNotIn(FAKE_SECRETS["GitHub classic"], self.caught("secrets", "file name"))

    # ---- email and home paths ----
    def test_email(self):
        self.write("a.txt", f"by {FAKE_EMAIL}")
        self.assertNotIn(FAKE_EMAIL, self.caught("email"))

    def test_home_paths(self):
        for text in (FAKE_HOME, "/" + "home/thabo/x", "C:" + "\\Users\\thabo\\x", "file://" + FAKE_HOME,
                     "-" + "Users-thabo-Desktop", "/" + "private/tmp/abc/x"):
            with self.subTest(text):
                self.write("a.txt", f"open {text}")
                self.caught("home-path")

    # ---- blocklist ----
    def test_home_path_in_json(self):
        self.write("a.json", '{"p": "' + FAKE_HOME.replace("/", "\\/") + '"}')
        self.caught("home-path")

    def test_blocklist(self):
        self.write("tools/blocklist.local.txt", "# private\n\nZebra Quartz\n")
        for text in ("for Zebra Quartz", "zebra-quartz", "ZEBRA_QUARTZ_final", "ZebraQuartz"):
            with self.subTest(text):
                self.write("a.txt", text)
                self.assertNotRegex(self.caught("blocklist", "line 3").lower(), "zebra|quartz")
        self.write("a.txt", "zebras and quartzite")
        self.passes()

    def test_blocklist_term_in_file_name_is_not_printed(self):
        self.write("tools/blocklist.local.txt", "Zebra Quartz\n")
        self.write("zebra-quartz/plan.txt", FAKE_EMAIL)
        self.assertNotIn("zebra", self.caught("blocklist").lower())

    def test_blocklist_file_itself(self):
        self.write("tools/blocklist.local.txt", "Zebra Quartz\n")
        self.passes()
        self.git("add", "-f", "tools/blocklist.local.txt")
        self.caught("blocklist", "must never be published")

    def test_missing_blocklist_is_mentioned(self):
        self.assertIn("private terms were not checked", self.passes())

    # ---- file types and size ----
    def test_file_types(self):
        for name in ("a.pdf", "a.png", "a.JPG", "a.mp3", "a.wav", "a.mp4", "a.mov", "a.zip", "a.tar.gz", "a.docx",
                     "a.xlsx", "a.shp", "a.dbf", ".env", ".env.local", "a.woff2", "a.pem"):
            with self.subTest(name):
                self.write(name, "x")
                self.caught("file-type", name)
                (self.root / name).unlink()
        self.passes()

    def test_renamed_files(self):
        for data in (b"%PDF-1.7 x", PNG, b"PK\x03\x04 x", b"\x00\x00\x00\x18ftypmp42", b"\x00\x00\x27\x0a00"):
            with self.subTest(data[:8]):
                self.write("a.txt", data)
                self.caught("file-type", "content is")

    def test_image_allowlist(self):
        self.write("docs/hero.png", PNG)
        self.write("docs/crest.png", PNG)
        self.write("tools/image_allowlist.txt", "# ours\ndocs/hero.png\n")
        self.assertNotIn("hero.png", self.caught("file-type", "crest.png"))
        (self.root / "docs/crest.png").unlink()
        self.passes()

    def test_picture_hidden_in_svg(self):
        self.write("a.svg", '<svg><image href="data:image/' + 'png;base64,AAAA"/></svg>')
        self.caught("file-type", "embedded")

    def test_big_file(self):
        self.write("a.txt", b"x" * (check.MAX_BYTES + 1))
        self.caught("file-size", "a.txt")
        self.write("a.txt", b"x" * check.MAX_BYTES)
        self.passes()

    # ---- video folders ----
    def test_video_folder_parts(self):
        for name, message in (("README.md", "no README.md"), ("SOURCES.md", "no SOURCES.md"),
                              ("data/a.csv", "no files in data/")):
            with self.subTest(name):
                path = self.root / "videos/one" / name
                saved = path.read_bytes()
                path.unlink()
                self.caught("video-folder", message)
                path.write_bytes(saved)
        (self.root / "videos/two").mkdir()
        self.caught("video-folder", "videos/two")

    def test_ignored_file_does_not_count(self):
        self.write(".gitignore", "SOURCES.md\n")
        self.caught("video-folder", "no SOURCES.md")

    # ---- CSV ----
    def test_broken_csv(self):
        cases = {"short row": "a,b\n1\n", "long row": "a,b\n1,2,3\n", "blank row": "a,b\n1,2\n\n3,4\n",
                 "open quote": 'a,b\n1,"2\n', "text after quote": 'a,b\n"1"x,2\n', "empty": "", "no rows": "a,b\n",
                 "same header": "a,a\n1,2\n", "no header name": "a,\n1,2\n", "not UTF-8": b"a,b\n\xe9,2\n",
                 "nul": b"a,b\n1,\x002\n"}
        for name, content in cases.items():
            with self.subTest(name):
                self.write("videos/one/data/a.csv", content)
                self.caught("csv", "a.csv")

    # ---- links ----
    def test_dead_links(self):
        for text in ("[x](gone.md)", "![x](img/gone.svg)", "[x]: gone.md", '<img src="gone.svg">', "[x](readme.md)",
                     "[x](../outside.md)", "[x](ignored/a.md)", '[x](<my file.md> "title")', "[x](a_(b).md)"):
            with self.subTest(text):
                self.write("ignored/a.md", "x")
                self.write("page.md", f"line 1\n\n{text}\n")
                self.caught("dead-link", "page.md:3")

    def test_good_links(self):
        self.write("my file.md", "x")
        self.write("a_(b).md", "x")
        self.write("page.md", "[a](README.md#hello) [b](/README.md) [c](videos/one/) [d](my%20file.md) [e](a_(b).md)\n"
                              "[f](https://example.com/x) [g](#here) `[h](gone.md)`\n\n```\n[i](gone.md)\n```\n")
        self.passes()

    # ---- git: staged files and history ----
    def test_staged_version_is_checked(self):
        self.write("a.txt", FAKE_SECRETS["Google"])
        self.git("add", "a.txt")
        self.write("a.txt", "clean now")
        self.caught("secrets", "staged version")

    def test_ignored_files_are_skipped(self):
        self.write("ignored/a.txt", FAKE_SECRETS["Google"])
        self.passes()

    def test_history_keeps_deleted_files(self):
        self.write("tools/blocklist.local.txt", "Zebra Quartz\n")
        self.write("a.txt", f"{FAKE_SECRETS['Mapbox public']}\n{FAKE_EMAIL}\n{FAKE_HOME}\nzebra quartz\n")
        self.write("b.pdf", "x")
        self.write("c.txt", b"x" * (check.MAX_BYTES + 1))
        self.commit()
        for name in ("a.txt", "b.pdf", "c.txt"):
            (self.root / name).unlink()
        self.commit()
        for rule in ("secrets", "email", "home-path", "blocklist", "file-type", "file-size"):
            with self.subTest(rule):
                self.caught(rule, "history")

    def test_history_on_another_branch(self):
        self.commit()
        self.git("checkout", "-q", "-b", "side")
        self.write("a.txt", FAKE_SECRETS["GitHub classic"])
        self.commit()
        self.git("checkout", "-q", "-")
        self.caught("secrets", "history")

    def test_commit_message_and_author(self):
        self.commit("sent to " + FAKE_EMAIL)
        self.caught("email", "commit")

    def test_author_email(self):
        self.git("config", "user.email", FAKE_EMAIL)
        self.assertNotIn(FAKE_EMAIL, self.passes())
        self.assertIn("would publish your email", self.run_check()[1])
        self.commit()
        self.caught("email", "commit")

    def test_stops_when_git_is_broken(self):
        shutil.rmtree(self.root / ".git")
        (self.root / ".git").mkdir()
        self.assertEqual(self.run_check()[0], 2)

    # ---- hooks and speed ----
    def test_hooks_block_and_allow(self):
        shutil.copytree(HERE / "hooks", self.root / "tools/hooks")
        shutil.copy(HERE / "check.py", self.root / "tools/check.py")
        self.git("config", "core.hooksPath", "tools/hooks")
        self.commit()
        self.write("a.txt", FAKE_EMAIL)
        with self.assertRaises(subprocess.CalledProcessError):
            self.commit()
        # Skip the commit hook, so the push hook has to catch it.
        self.git("commit", "-q", "--no-verify", "-m", "slipped in")
        remote = Path(tempfile.mkdtemp(prefix="check-remote-"))
        try:
            subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
            with self.assertRaises(subprocess.CalledProcessError):
                self.git("push", "-q", str(remote), "HEAD:refs/heads/main")
            self.git("reset", "-q", "--hard", "HEAD~1")
            self.git("push", "-q", str(remote), "HEAD:refs/heads/main")
        finally:
            shutil.rmtree(remote)

    def test_fast_enough(self):
        self.write("videos/one/data/big.csv", "id,name\n" + "123456,some place name here\n" * 340000)
        self.write("long.txt", "a" * 9_000_000)
        self.commit()
        # Processor time, not clock time, so a busy computer can't fail this.
        start = sum(os.times()[:4])
        self.passes()
        self.assertLess(sum(os.times()[:4]) - start, 20)


if __name__ == "__main__":
    unittest.main()
