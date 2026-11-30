"""Run the original script in isolation, without changing its source or data."""
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest


PROJECT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT / 'main.py'


@pytest.fixture
def app(tmp_path, monkeypatch, capsys):
    # main.py executes on import, reads library.json and writes report.json.
    # Executing it with empty data in a temporary directory also exposes its functions.
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'library.json').write_text(
        json.dumps({'books': [], 'readers': [], 'loans': []}), encoding='utf-8'
    )
    namespace = runpy.run_path(str(SCRIPT))
    capsys.readouterr()
    return namespace


@pytest.fixture
def sample():
    return {
        'books': [
            {'id': 1, 'title': 'Книга А', 'author': 'Автор А', 'year': 2000,
             'genre': 'роман', 'price': 100},
            {'id': 2, 'title': 'Книга Б', 'author': 'Автор Б', 'year': 2001,
             'genre': 'фантастика', 'price': 250},
            {'id': 3, 'title': 'Книга В', 'author': 'Автор В', 'year': 2002,
             'genre': 'роман', 'price': 700},
        ],
        'readers': [{'id': 10, 'name': 'Анна'}, {'id': 20, 'name': 'Борис'},
                    {'id': 30, 'name': 'Вера'}],
        'loans': [
            {'book_id': 1, 'reader_id': 10, 'status': 'active'},
            {'book_id': 2, 'reader_id': 10, 'status': 'active'},
            {'book_id': 3, 'reader_id': 10, 'status': 'returned'},
            {'book_id': 2, 'reader_id': 20, 'status': 'returned'},
        ],
    }


@pytest.fixture
def run_program(tmp_path):
    def run(data=None, raw=None):
        source = tmp_path / 'library.json'
        if raw is not None:
            source.write_text(raw, encoding='utf-8')
        elif data is not None:
            source.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        completed = subprocess.run(
            [sys.executable, str(SCRIPT)], cwd=tmp_path,
            capture_output=True, text=True, encoding='utf-8', timeout=10,
        )
        output = tmp_path / 'report.json'
        report = json.loads(output.read_text(encoding='utf-8')) if output.exists() else None
        return completed, report
    return run
