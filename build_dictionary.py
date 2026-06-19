# -*- coding: utf-8 -*-
"""Download open dictionaries and build the local lookup database."""

from __future__ import annotations

import csv
import gzip
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SOURCE_DIR = DATA_DIR / "sources"
DB_PATH = DATA_DIR / "translator_dictionary.sqlite3"

ECDICT_URL = "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv"
CC_CEDICT_URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"

CEDICT_RE = re.compile(r"^(\S+)\s+(\S+)\s+\[(.+?)\]\s+/(.+)/$")


def download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0:
        print(f"Using existing {path}", flush=True)
        return

    print(f"Downloading {url}", flush=True)
    request = Request(url, headers={"User-Agent": "QuickTranslatorDictionaryBuilder/1.0"})
    with urlopen(request, timeout=60) as response, path.open("wb") as output:
        shutil.copyfileobj(response, output)
    print(f"Saved {path}", flush=True)


def init_database(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS entries;
        DROP TABLE IF EXISTS meta;

        CREATE TABLE entries (
            id INTEGER PRIMARY KEY,
            source TEXT NOT NULL,
            lang TEXT NOT NULL,
            term TEXT NOT NULL,
            normalized TEXT NOT NULL,
            reading TEXT NOT NULL DEFAULT '',
            definition TEXT NOT NULL,
            rank INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE INDEX idx_entries_lang_normalized ON entries(lang, normalized);
        CREATE INDEX idx_entries_lang_term ON entries(lang, term);
        """
    )


def normalize_english(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def clean_translation(text: str) -> str:
    text = text.replace("\\n", "\n")
    return "; ".join(part.strip() for part in re.split(r"[\n\r]+", text) if part.strip())


def import_ecdict(conn: sqlite3.Connection, csv_path: Path) -> int:
    inserted = 0
    batch = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            term = (row.get("word") or "").strip()
            translation = clean_translation(row.get("translation") or "")
            if not term or not translation:
                continue

            reading = (row.get("phonetic") or "").strip()
            rank_text = (row.get("frq") or row.get("bnc") or "0").strip()
            try:
                rank = int(float(rank_text))
            except ValueError:
                rank = 0

            batch.append(("ECDICT", "en", term, normalize_english(term), reading, translation, rank))
            if len(batch) >= 5000:
                conn.executemany(
                    "INSERT INTO entries(source, lang, term, normalized, reading, definition, rank) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    batch,
                )
                inserted += len(batch)
                batch.clear()

    if batch:
        conn.executemany(
            "INSERT INTO entries(source, lang, term, normalized, reading, definition, rank) VALUES (?, ?, ?, ?, ?, ?, ?)",
            batch,
        )
        inserted += len(batch)

    return inserted


def import_cc_cedict(conn: sqlite3.Connection, gz_path: Path) -> int:
    inserted = 0
    batch = []

    with gzip.open(gz_path, "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            match = CEDICT_RE.match(line)
            if not match:
                continue

            traditional, simplified, pinyin, raw_defs = match.groups()
            definitions = "; ".join(part.strip() for part in raw_defs.split("/") if part.strip())
            if not definitions:
                continue

            terms = [simplified]
            if traditional != simplified:
                terms.append(traditional)

            for term in terms:
                batch.append(("CC-CEDICT", "zh-CN", term, term, pinyin, definitions, 0))

            if len(batch) >= 5000:
                conn.executemany(
                    "INSERT INTO entries(source, lang, term, normalized, reading, definition, rank) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    batch,
                )
                inserted += len(batch)
                batch.clear()

    if batch:
        conn.executemany(
            "INSERT INTO entries(source, lang, term, normalized, reading, definition, rank) VALUES (?, ?, ?, ?, ?, ?, ?)",
            batch,
        )
        inserted += len(batch)

    return inserted


def set_meta(conn: sqlite3.Connection, **values: str | int) -> None:
    conn.executemany(
        "INSERT INTO meta(key, value) VALUES (?, ?)",
        [(key, str(value)) for key, value in values.items()],
    )


def build_database() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)

    ecdict_csv = SOURCE_DIR / "ecdict.csv"
    cedict_gz = SOURCE_DIR / "cedict_1_0_ts_utf-8_mdbg.txt.gz"

    download(ECDICT_URL, ecdict_csv)
    download(CC_CEDICT_URL, cedict_gz)

    with tempfile.NamedTemporaryFile(prefix="translator_dictionary_", suffix=".sqlite3", delete=False) as temp_file:
        temp_db_path = Path(temp_file.name)

    try:
        conn = sqlite3.connect(temp_db_path)
        try:
            init_database(conn)
            print("Importing ECDICT...", flush=True)
            ecdict_count = import_ecdict(conn, ecdict_csv)
            print(f"Imported {ecdict_count:,} ECDICT entries", flush=True)

            print("Importing CC-CEDICT...", flush=True)
            cedict_count = import_cc_cedict(conn, cedict_gz)
            print(f"Imported {cedict_count:,} CC-CEDICT entries", flush=True)

            set_meta(
                conn,
                built_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ecdict_entries=ecdict_count,
                cedict_entries=cedict_count,
                ecdict_url=ECDICT_URL,
                cc_cedict_url=CC_CEDICT_URL,
            )
            conn.commit()
            conn.execute("VACUUM")
        finally:
            conn.close()

        temp_db_path.replace(DB_PATH)
    finally:
        if temp_db_path.exists():
            temp_db_path.unlink()

    print(f"Dictionary database ready: {DB_PATH}", flush=True)


def main() -> int:
    try:
        build_database()
    except Exception as exc:
        print(f"Failed to build dictionary: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
