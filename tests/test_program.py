import json

import pytest

from conftest import PROJECT


def test_complete_report_on_hand_calculated_data(run_program, sample):
    process, report = run_program(sample)
    assert process.returncode == 0, process.stderr
    assert report == {
        'summary': {'total_books': 3, 'total_readers': 3, 'total_loans': 4,
                    'active_loans': 2, 'total_debt': 350},
        'top_readers': [
            {'name': 'Анна', 'active_books': 2, 'total_cost': 350,
             'most_expensive_book': 'Книга Б'},
            {'name': 'Борис', 'active_books': 0, 'total_cost': 0, 'most_expensive_book': ''},
            {'name': 'Вера', 'active_books': 0, 'total_cost': 0, 'most_expensive_book': ''},
        ],
        'genre_statistics': {
            'роман': {'book_count': 2, 'total_value': 800, 'popularity': 2},
            'фантастика': {'book_count': 1, 'total_value': 250, 'popularity': 2},
        },
        'debtors': [{'name': 'Анна', 'books_taken': 3, 'books_not_returned': 2,
                     'debt_amount': 350}],
    }
    assert 'Книг: 3' in process.stdout
    assert 'Читателей: 3' in process.stdout
    assert 'Выдач: 4' in process.stdout
    assert 'Отчёт записан в report.json' in process.stdout


def test_original_dataset_summary_and_top(run_program):
    data = json.loads((PROJECT / 'library.json').read_text(encoding='utf-8'))
    process, report = run_program(data)
    assert process.returncode == 0, process.stderr
    assert report['summary'] == {
        'total_books': 20, 'total_readers': 8, 'total_loans': 180,
        'active_loans': 34, 'total_debt': 16800,
    }
    assert [r['name'] for r in report['top_readers']] == [
        'Васильева Ольга', 'Петрова Анна', 'Сидоров Сергей',
        'Смирнов Алексей', 'Иванов Иван',
    ]
    assert '"Собачье сердце" (взята 16 раз)' in process.stdout


@pytest.mark.parametrize('count', [0, 1, 4, 5, 6])
def test_top_five_boundary_counts(run_program, count):
    data = {'books': [], 'readers': [], 'loans': []}
    for i in range(1, count + 1):
        data['books'].append({'id': i, 'title': str(i), 'author': 'Автор',
                              'genre': 'роман', 'price': 10})
        data['readers'].append({'id': i, 'name': f'Читатель {i}'})
        data['loans'].extend(
            {'book_id': i, 'reader_id': i, 'status': 'active'} for _ in range(i)
        )
    process, report = run_program(data)
    assert process.returncode == 0, process.stderr
    expected = [f'Читатель {i}' for i in range(count, max(0, count - 5), -1)]
    assert [r['name'] for r in report['top_readers']] == expected


def test_report_has_no_debtors_after_all_books_returned(run_program, sample):
    for loan in sample['loans']:
        loan['status'] = 'returned'
    process, report = run_program(sample)
    assert process.returncode == 0, process.stderr
    assert report['debtors'] == []
    assert report['summary']['active_loans'] == 0
    assert report['summary']['total_debt'] == 0


def test_equal_activity_sorted_by_current_cost(run_program, sample):
    sample['loans'] = [
        {'book_id': 1, 'reader_id': 10, 'status': 'active'},
        {'book_id': 2, 'reader_id': 20, 'status': 'active'},
    ]
    process, report = run_program(sample)
    assert process.returncode == 0, process.stderr
    assert [r['name'] for r in report['top_readers']] == ['Борис', 'Анна', 'Вера']


def test_report_overwritten_not_appended(run_program, sample, tmp_path):
    (tmp_path / 'report.json').write_text('{"obsolete":true}', encoding='utf-8')
    process, report = run_program(sample)
    assert process.returncode == 0, process.stderr
    assert 'obsolete' not in report
    assert report['summary']['total_books'] == 3


def test_report_keeps_cyrillic_readable(run_program, sample, tmp_path):
    process, report = run_program(sample)
    assert process.returncode == 0, process.stderr
    text = (tmp_path / 'report.json').read_text(encoding='utf-8')
    assert 'Анна' in text
    assert 'Книга Б' in text
    assert '\\u0410' not in text


@pytest.mark.parametrize('raw,error', [(None, 'FileNotFoundError'), ('{broken', 'JSONDecodeError')])
def test_invalid_source_does_not_produce_report(run_program, raw, error):
    # Characterization of current error handling, not a requirement for a friendly UI.
    process, report = run_program(raw=raw)
    assert process.returncode != 0
    assert error in process.stderr
    assert report is None
