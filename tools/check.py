#!/usr/bin/env python3
"""Safety check. Run it before you commit or publish:

    python3 tools/check.py

It looks at every file git would publish, and at the whole git history, for:
  secrets      API keys, tokens and private keys
  email        email addresses, also in commit details
  home-path    folder paths from someone's computer
  blocklist    private terms listed in tools/blocklist.local.txt
  file-type    PDFs, pictures, audio, video, archives, office files, shapefiles, .env
  file-size    files over 10 MB
  video-folder a video folder with no README.md, SOURCES.md or data/
  csv          CSV files with broken rows
  dead-link    links in Markdown to files that are not there

It ends with code 1 if it finds a problem and code 2 if it could not run.
Matches are never printed in full. Python 3.9+, standard library only.

Private terms: put 1 per line in tools/blocklist.local.txt. Git ignores that file.
Turn the hooks on once per copy of the repo:  git config core.hooksPath tools/hooks
"""
import argparse
import csv
import fnmatch
import hashlib
import io
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

MAX_BYTES = 10 * 1000 * 1000
BLOCKLIST = "tools/blocklist.local.txt"
IMAGE_ALLOWLIST = "tools/image_allowlist.txt"

IMAGES = set("png jpg jpeg jpe gif webp avif bmp tif tiff heic heif ico icns psd ai eps raw cr2 nef".split())
BLOCKED = {
    "document": set("pdf doc docx docm dot dotx xls xlsx xlsm xlsb ppt pptx pptm odt ods odp rtf pages numbers key".split()),
    "audio": set("mp3 wav m4a aac flac ogg oga opus aif aiff wma mid midi".split()),
    "video": set("mp4 mov m4v avi mkv webm mpg mpeg wmv prproj aep".split()),
    "archive": set("zip gz tgz tar bz2 tbz xz 7z rar zst dmg iso jar whl".split()),
    "shapefile or map database": set("shp shx dbf prj sbn sbx cpg qix gpkg gdb kmz mbtiles".split()),
    "font": set("ttf otf woff woff2 eot".split()),
    "key file": set("pem p12 pfx jks keystore ppk".split()),
}
# First bytes of a file, so a renamed file is still caught.
MAGIC = [
    (b"%PDF-", "document"), (b"PK\x03\x04", "archive"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "document"),
    (b"\x1f\x8b", "archive"), (b"7z\xbc\xaf\x27\x1c", "archive"), (b"Rar!\x1a\x07", "archive"),
    (b"BZh", "archive"), (b"\xfd7zXZ\x00", "archive"), (b"SQLite format 3\x00", "shapefile or map database"),
    (b"\x00\x00\x27\x0a", "shapefile or map database"), (b"ID3", "audio"), (b"\xff\xfb", "audio"),
    (b"fLaC", "audio"), (b"OggS", "audio"), (b"\x1aE\xdf\xa3", "video"), (b"wOFF", "font"), (b"wOF2", "font"),
    (b"\x89PNG\r\n\x1a\n", "image"), (b"\xff\xd8\xff", "image"), (b"GIF87a", "image"), (b"GIF89a", "image"),
    (b"II*\x00", "image"), (b"MM\x00*", "image"), (b"8BPS", "image"),
]

B = r"(?<![A-Za-z0-9])"  # the match must not start in the middle of a word
SECRETS = [
    ("Mapbox token", B + r"[pst]k\.eyJ[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]+)?"),
    ("GitHub token", B + r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})"),
    ("Anthropic key", B + r"sk-ant-[A-Za-z0-9_-]{16,}"),
    ("OpenAI key", B + r"sk-(?!ant-)(?=[A-Za-z_-]*[0-9])[A-Za-z0-9_-]{20,}"),
    ("Google key", B + r"(?:AIza[A-Za-z0-9_-]{35}|GOCSPX-[A-Za-z0-9_-]{20,}|ya29\.[A-Za-z0-9_-]{20,})"),
    ("AWS key", B + r"(?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{16}(?![A-Za-z0-9])"),
    ("AWS secret", r"(?i)aws.{0,20}secret.{0,20}[=:]\s*[\"']?[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])"),
    ("Resend key", B + r"re_[A-Za-z0-9]{6,12}_[A-Za-z0-9]{16,}"),
    ("Stripe or ElevenLabs key", B + r"(?:[srp]k_(?:live|test)_[A-Za-z0-9]{16,}|sk_[0-9a-f]{40,})"),
    ("Slack token", B + r"xox[abeoprs]-[A-Za-z0-9-]{10,}"),
    ("signed web token", B + r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("private key", r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"),
    ("password or key in code", r"(?i)(?:api[_-]?key|secret|token|passw(?:or)?d)[\"']?\s*[:=]\s*"
                                r"[\"'](?=[^\"'\s]*[0-9])[A-Za-z0-9_+/=.\-]{20,}[\"']"),
    ("key without quotes", r"(?i)\b[a-z0-9_]*(?:api[_-]?key|secret|token|password|passwd)\s*[:=]\s*"
                           r"(?=[A-Za-z_+/=\-]*[0-9])[A-Za-z0-9_+/=\-]{16,}(?![\w(.\[])"),
    ("bearer token", r"(?i)\bbearer\s+(?=[A-Za-z._~+/=\-]*[0-9])[A-Za-z0-9._~+/=\-]{20,}"),
]
SECRETS = [(name, re.compile(rx)) for name, rx in SECRETS]

HOME = re.compile(
    r"(?<![\w.\-])/(?:Users|home)/(?P<a>[A-Za-z0-9._\-]+)"
    r"|\\/(?:Users|home)\\/(?P<f>[A-Za-z0-9._\-]+)"
    r"|(?i:%2F(?:Users|home)%2F)(?P<b>[A-Za-z0-9._\-]+)"
    r"|(?i:\b[A-Z]:[\\/]+Users[\\/]+)(?P<c>[A-Za-z0-9._\-]+)"
    r"|(?<![\w])-Users-(?P<d>[A-Za-z0-9._]+)-"
    r"|(?<![\w.\-])/private/(?:tmp|var)/(?P<e>[A-Za-z0-9._\-]+)")
HOME_EXAMPLES = {"you", "yourname", "your-name", "your_name", "username", "user", "name", "me", "shared", "runner"}

EMAIL_LEFT = re.compile(r"[A-Za-z0-9._%+\-]{1,64}\Z")
EMAIL_RIGHT = re.compile(r"(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,62})\.)+([A-Za-z]{2,24})(?![A-Za-z0-9])")
EMAIL_OK = re.compile(r"(?i)(?:.*[@.]example\.(?:com|org|net)|.*\.(?:example|invalid|test|localhost)"
                      r"|.*@users\.noreply\.github\.com|no-?reply@.*|git@(?:github|gitlab)\.com)\Z")
NOT_TLD = IMAGES | {"svg", "css", "js", "json", "html", "py", "md", "mjs", "ts"}

EMBEDDED = re.compile(r"data:(?:image/(?!svg)|font/|application/(?:font|x-font|pdf)|audio/|video/)[\w.+\-]+", re.I)


class CannotRun(Exception):
    pass


def mask(text):
    """Enough to find the problem, never enough to use it."""
    return f"{text[:4]}... ({len(text)} characters)"


def git(root, *args, stdin=None):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True)
    except FileNotFoundError:
        raise CannotRun("git is not installed")
    if done.returncode:
        raise CannotRun(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def git_objects(root, ids):
    """Yield (id, type, bytes) for each object. Big blobs come back as None to save memory."""
    ids = list(ids)
    if not ids:
        return
    sizes = {}
    out = git(root, "cat-file", "--batch-check", stdin=("\n".join(ids) + "\n").encode())
    for line in out.decode().splitlines():
        parts = line.split()
        if len(parts) != 3:
            raise CannotRun(f"git could not read an object: {line}")
        sizes[parts[0]] = (parts[1], int(parts[2]))
    wanted = []
    for oid, (kind, size) in sizes.items():
        if kind == "blob" and size > MAX_BYTES:
            yield oid, kind, size, None
        elif kind != "tree":
            wanted.append(oid)
    for start in range(0, len(wanted), 200):
        out = git(root, "cat-file", "--batch", stdin=("\n".join(wanted[start:start + 200]) + "\n").encode())
        pos = 0
        while pos < len(out):
            end = out.index(b"\n", pos)
            oid, kind, size = out[pos:end].decode().split()
            size = int(size)
            yield oid, kind, size, out[end + 1:end + 1 + size]
            pos = end + 2 + size


def blob_id(data, length):
    algo = hashlib.sha256 if length == 64 else hashlib.sha1
    return algo(b"blob %d\x00" % len(data) + data).hexdigest()


def to_text(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace")


class Checker:
    def __init__(self, root, history=True):
        self.root = Path(root).resolve()
        self.history = history
        self.problems = []   # (rule, place, message)
        self.warnings = []
        self.seen = set()
        self.terms = self.load_blocklist()
        self.allowed_images = self.load_lines(IMAGE_ALLOWLIST)
        self.is_repo = (self.root / ".git").exists()

    # ---- settings -------------------------------------------------------
    def load_lines(self, name):
        path = self.root / name
        if not path.is_file():
            return []
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        return [s.strip() for s in lines if s.strip() and not s.lstrip().startswith("#")]

    def load_blocklist(self):
        if not (self.root / BLOCKLIST).is_file():
            self.warnings.append(f"no {BLOCKLIST}, so private terms were not checked")
            return []
        terms = []
        for number, line in enumerate((self.root / BLOCKLIST).read_text(encoding="utf-8-sig").splitlines(), 1):
            line = unicodedata.normalize("NFKC", line.strip())
            words = [w for w in re.split(r"[\s_\-]+", line) if w]
            if not words or line.startswith("#"):
                continue
            # "Some Name" also catches some-name, some_name, SomeName and SOME NAME
            rx = r"(?<![^\W_])" + r"[\s_\-]*".join(map(re.escape, words)) + r"(?![^\W_])"
            terms.append((number, re.compile(rx, re.I)))
        if not terms:
            self.warnings.append(f"{BLOCKLIST} is empty, so private terms were not checked")
        return terms

    # ---- reporting ------------------------------------------------------
    def clean(self, text):
        """Take private details out of anything we print, file names included."""
        for number, rx in self.terms:
            text = rx.sub(f"[private term {number}]", text)
        for _, rx in SECRETS:
            text = rx.sub("[secret]", text)
        for found in sorted(set(self.emails(text)), key=len, reverse=True):
            text = text.replace(found, "[email]")
        return text.encode("ascii", "backslashreplace").decode()

    def add(self, rule, place, message):
        item = (rule, self.clean(place), self.clean(message))
        if item not in self.seen:
            self.seen.add(item)
            self.problems.append(item)

    # ---- text rules -----------------------------------------------------
    @staticmethod
    def emails(text):
        at = text.find("@")
        while at != -1:
            left = EMAIL_LEFT.search(text[max(0, at - 64):at])
            right = EMAIL_RIGHT.match(text, at + 1, at + 255)
            if left and right and right.group(1).lower() not in NOT_TLD:
                yield left.group() + "@" + right.group()
            at = text.find("@", at + 1)

    def scan_text(self, place, text):
        def line_of(pos):
            return f"{place}:{text.count(chr(10), 0, pos) + 1}"

        for name, rx in SECRETS:
            for m in rx.finditer(text):
                self.add("secrets", line_of(m.start()), f"looks like a {name}: {mask(m.group())}")
        for address in set(self.emails(text)):
            if not EMAIL_OK.match(address):
                self.add("email", line_of(text.find(address)), f"email address: {address[:2]}...@...")
        for m in HOME.finditer(text):
            who = next(g for g in m.groups() if g)
            if who.lower().rstrip(".") not in HOME_EXAMPLES:
                self.add("home-path", line_of(m.start()), "path from someone's computer")
        plain = unicodedata.normalize("NFKC", text)
        for number, rx in self.terms:
            m = rx.search(plain)
            if m:
                line = plain.count("\n", 0, m.start()) + 1
                self.add("blocklist", f"{place}:{line}", f"private term from line {number} of your blocklist")

    # ---- file rules -----------------------------------------------------
    def scan_path(self, path, place=None):
        place = place or path
        name = path.rsplit("/", 1)[-1].lower()
        ext = name.rsplit(".", 1)[-1] if "." in name else ""
        for number, rx in self.terms:
            if rx.search(unicodedata.normalize("NFKC", path)):
                self.add("blocklist", place, f"file name has the private term from line {number} of your blocklist")
        for kind, rx in SECRETS:
            if rx.search(path):
                self.add("secrets", place, f"file name looks like a {kind}")
        for address in self.emails(path):
            if not EMAIL_OK.match(address):
                self.add("email", place, "email address in the file name")
        if path == BLOCKLIST or name == Path(BLOCKLIST).name:
            self.add("blocklist", place, "the private blocklist itself must never be published")
        if name == ".env" or name.startswith(".env.") or ext == "env":
            self.add("file-type", place, "settings file that often holds keys (.env)")
        elif ext in IMAGES:
            if not self.image_allowed(path):
                self.add("file-type", place, f"picture not listed in {IMAGE_ALLOWLIST}")
        else:
            for kind, extensions in BLOCKED.items():
                if ext in extensions:
                    self.add("file-type", place, f"{kind} file (.{ext})")

    def image_allowed(self, path):
        return any(fnmatch.fnmatchcase(path, pattern) for pattern in self.allowed_images)

    def scan_content(self, path, data, place=None):
        place = place or path
        kind = next((k for magic, k in MAGIC if data.startswith(magic)), None)
        if kind is None and data[4:8] == b"ftyp":
            kind = "image" if data[8:12] in (b"heic", b"heix", b"mif1", b"avif") else "video"
        if kind is None and data[:4] == b"RIFF":
            kind = {b"WEBP": "image", b"WAVE": "audio"}.get(data[8:12], "video")
        if kind == "image" and self.image_allowed(path):
            kind = None
        if kind:
            self.add("file-type", place, f"the content is {kind} data")
        text = to_text(data)
        self.scan_text(place, text)
        if path.lower().endswith((".svg", ".html", ".css")):
            m = EMBEDDED.search(text)
            if m:
                self.add("file-type", place, "has a picture, font or other file embedded in it")

    def scan_size(self, path, size, place=None):
        if size > MAX_BYTES:
            self.add("file-size", place or path, f"{size / 1e6:.1f} MB, the limit is {MAX_BYTES / 1e6:.0f} MB")

    def check_csv(self, path, data):
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return self.add("csv", path, "not saved as UTF-8")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return self.add("csv", path, "not saved as UTF-8")
        if "\x00" in text:
            return self.add("csv", path, "has empty (NUL) bytes in it")
        csv.field_size_limit(MAX_BYTES * 2)
        reader = csv.reader(io.StringIO(text, newline=""), strict=True,
                            delimiter="\t" if path.lower().endswith(".tsv") else ",")
        header, rows, broken = None, 0, []
        try:
            for row in reader:
                if header is None:
                    header = row
                    continue
                rows += 1
                if len(row) != len(header):
                    broken.append((reader.line_num, len(row)))
        except csv.Error as error:
            self.add("csv", f"{path}:{reader.line_num}", f"cannot be read: {error}")
        if not header:
            return self.add("csv", path, "is empty or starts with a blank line")
        if any(not h.strip() for h in header) or len(set(header)) != len(header):
            self.add("csv", f"{path}:1", "a column has no name, or 2 columns share a name")
        if not rows:
            self.add("csv", path, "has a header but no rows")
        for line, cells in broken[:5]:
            self.add("csv", f"{path}:{line}", f"row has {cells} cells, the header has {len(header)}")
        if len(broken) > 5:
            self.add("csv", path, f"{len(broken)} broken rows in all")

    def check_links(self, path, data, published):
        text = to_text(data)

        def blank(m):
            return re.sub(r"[^\n]", " ", m.group())

        text = re.sub(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", blank, text, flags=re.S | re.M)
        text = re.sub(r"<!--.*?-->", blank, text, flags=re.S)
        text = re.sub(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", blank, text)
        found = [(m.start(), m.group(1)) for rx in (
            r"\]\(\s*(<[^>\n]*>|(?:[^()\s]|\([^()\s]*\))+)",
            r"^ {0,3}\[[^\]\n]+\]:\s*(<[^>\n]*>|\S+)",
            r"(?i)<(?:a|img|source)\b[^>]*?\b(?:href|src|srcset)\s*=\s*[\"']([^\"'\s]+)",
        ) for m in re.finditer(rx, text, re.M)]
        for pos, link in found:
            link = link.strip("<>")
            if re.match(r"[A-Za-z][A-Za-z0-9+.\-]*:|//|#", link):
                continue
            target = unquote(re.split(r"[?#]", link)[0])
            if not target:
                continue
            base = "" if target.startswith("/") else os.path.dirname(path)
            full = os.path.normpath(os.path.join(base, target.lstrip("/")))
            if full != "." and full not in published:
                line = text.count("\n", 0, pos) + 1
                self.add("dead-link", f"{path}:{line}", f"nothing would be published at: {link}")

    def check_video_folders(self, files):
        folders = {f.split("/")[1] for f in files if f.startswith("videos/") and f.count("/") >= 2}
        if (self.root / "videos").is_dir():
            folders |= {p.name for p in (self.root / "videos").iterdir() if p.is_dir() and not p.name.startswith(".")}
        for name in sorted(folders):
            here = f"videos/{name}/"
            for needed in ("README.md", "SOURCES.md"):
                if here + needed not in files:
                    self.add("video-folder", here, f"no {needed}")
            if not any(f.startswith(here + "data/") for f in files):
                self.add("video-folder", here, "no files in data/")

    # ---- the 2 passes ---------------------------------------------------
    def list_files(self):
        if self.is_repo:
            out = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
            return sorted({os.fsdecode(p) for p in out.split(b"\0") if p})
        self.warnings.append("this is not a git repo, so every file here was checked and there is no history")
        files = []
        for folder, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
            files += [os.path.relpath(os.path.join(folder, n), self.root).replace(os.sep, "/") for n in names]
        return sorted(set(files) - {BLOCKLIST})

    def check_files(self):
        files = self.list_files()
        # Deleted on disk but not yet in git's list: the index version is still checked below.
        published = {f for f in files if os.path.lexists(self.root / f)}
        folders = set()
        for f in published:
            while "/" in f:
                f = f.rsplit("/", 1)[0]
                folders.add(f)
        checked = set()
        for path in files:
            self.scan_path(path)
            full = self.root / path
            if full.is_symlink():
                self.scan_text(path, os.readlink(full))
                continue
            if full.is_dir():
                self.add("file-type", path, "a git repo inside this repo")
                continue
            if not full.exists():
                continue
            size = full.stat().st_size
            self.scan_size(path, size)
            if size > MAX_BYTES:
                continue
            data = full.read_bytes()
            checked.add(blob_id(data, 40))
            self.scan_content(path, data)
            if path.lower().endswith((".csv", ".tsv")):
                self.check_csv(path, data)
            if path.lower().endswith((".md", ".markdown")):
                self.check_links(path, data, published | folders)
        self.check_video_folders(published)
        self.check_index(checked)
        return len(files)

    def check_index(self, checked):
        """What is staged can differ from what is on disk, and the staged version is what gets committed."""
        if not self.is_repo:
            return
        staged = {}
        for entry in git(self.root, "ls-files", "-z", "--stage").split(b"\0"):
            if entry:
                info, path = entry.split(b"\t", 1)
                mode, oid, _ = info.decode().split()
                if mode != "160000" and oid not in checked:
                    staged[oid] = os.fsdecode(path)
        for oid, _, size, data in git_objects(self.root, staged):
            path = staged[oid]
            place = f"{path} (staged version)"
            self.scan_size(path, size, place)
            if data is not None:
                self.scan_content(path, data, place)
                if path.lower().endswith((".csv", ".tsv")):
                    self.check_csv(path, data)

    def check_history(self):
        if not (self.is_repo and self.history):
            return 0
        if git(self.root, "rev-parse", "--is-shallow-repository").strip() == b"true":
            self.warnings.append("this copy has only part of the history, so older commits were not checked")
        for ref in git(self.root, "for-each-ref", "--format=%(refname)").decode(errors="replace").splitlines():
            for number, rx in self.terms:
                if rx.search(ref):
                    self.add("blocklist", ref, f"branch or tag name has the private term from line {number}")
        scope = ["--exclude=refs/stash", "--all"]
        objects = {}
        for line in git(self.root, "rev-list", "--objects", *scope).split(b"\n"):
            if line:
                oid, _, path = line.partition(b" ")
                objects[oid.decode()] = os.fsdecode(path)
        if not objects:
            return 0
        names = git(self.root, "log", *scope, "-m", "--name-only", "--format=", "-z")
        for path in {os.fsdecode(p.strip(b"\n")) for p in names.split(b"\0") if p.strip(b"\n")}:
            self.scan_path(path, f"history: {path}")
        commits = 0
        for oid, kind, size, data in git_objects(self.root, objects):
            path = objects[oid]
            if kind == "blob":
                place = f"history {oid[:10]}: {path}"
                self.scan_size(path, size, place)
                if data is not None:
                    self.scan_content(path, data, place)
            else:
                commits += kind == "commit"
                self.scan_text(f"history: {kind} {oid[:10]} (author, date and message)", to_text(data))
        return commits

    def check_identity(self):
        """Every commit publishes the email address set in git."""
        if not self.is_repo:
            return
        done = subprocess.run(["git", "-C", str(self.root), "config", "user.email"], capture_output=True)
        address = os.environ.get("GIT_AUTHOR_EMAIL") or done.stdout.decode(errors="replace").strip()
        if not address or not EMAIL_OK.match(address):
            self.warnings.append("your next commit would publish your email address. Set the private one GitHub gives "
                                 "you:  git config user.email ID+NAME@users.noreply.github.com")

    def run(self):
        count = self.check_files()
        commits = self.check_history()
        self.check_identity()
        return count, commits


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check this repo before it is published.")
    parser.add_argument("--root", default=Path(__file__).resolve().parent.parent, help="folder to check")
    parser.add_argument("--no-history", action="store_true", help="skip the git history")
    args = parser.parse_args(argv)
    try:
        checker = Checker(args.root, history=not args.no_history)
        count, commits = checker.run()
    except (CannotRun, OSError, ValueError) as error:
        print(f"COULD NOT RUN: {error}", file=sys.stderr)
        return 2
    for text in checker.warnings:
        print(f"note: {text}")
    for rule, place, message in checker.problems:
        print(f"FAIL [{rule}] {place}  {message}")
    print(f"\nChecked {count} files and {commits} commits. "
          + (f"{len(checker.problems)} problems to fix." if checker.problems else "No problems found."))
    return 1 if checker.problems else 0


if __name__ == "__main__":
    sys.exit(main())
