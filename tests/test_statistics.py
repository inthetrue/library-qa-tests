from copy import deepcopy
import json

import pytest


def readers(app, data):
    return app['get_reader_statistics'](
        data['readers'], data['loans'], app['make_indexes'](data['books'])
    )


def books(app, data):
    return app['get_book_statistics'](
        data['books'], data['loans'], data['readers'],
        app['make_indexes'](data['books']),
    )


def test_load_json_with_cyrillic(app, sample, tmp_path):
    path = tmp_path / 'данные.json'
    path.write_text(json.dumps(sample, ensure_ascii=False), encoding='utf-8')
    assert app['load_data'](path) == sample


def test_load_missing_file(app, tmp_path):
    with pytest.raises(FileNotFoundError):
        app['load_data'](tmp_path / 'missing.json')


def test_load_invalid_json(app, tmp_path):
    path = tmp_path / 'invalid.json'
    path.write_text('{broken', encoding='utf-8')
    with pytest.raises(json.JSONDecodeError):
        app['load_data'](path)


def test_indexes_use_ids_not_positions(app):
    items = [{'id': 90, 'title': 'А'}, {'id': 12, 'title': 'Б'}]
    assert app['make_indexes'](items) == {90: items[0], 12: items[1]}


def test_empty_indexes(app):
    assert app['make_indexes']([]) == {}


def test_reader_mixed_statuses(app, sample):
    assert readers(app, sample)[0] == {
        'id': 10, 'name': 'Анна', 'books_taken': 3, 'returned_books': 1,
        'active_books': 2, 'total_cost': 350,
        'most_expensive_book': 'Книга Б', 'most_expensive_price': 250,
    }


def test_reader_without_loans(app, sample):
    assert readers(app, sample)[2] == {
        'id': 30, 'name': 'Вера', 'books_taken': 0, 'returned_books': 0,
        'active_books': 0, 'total_cost': 0,
        'most_expensive_book': '', 'most_expensive_price': 0,
    }


def test_returned_book_excluded_from_current_cost_and_maximum(app, sample):
    stat = readers(app, sample)[0]
    assert stat['total_cost'] == 350  # returned book costs 700
    assert stat['most_expensive_book'] == 'Книга Б'


def test_loans_do_not_leak_between_readers(app, sample):
    assert readers(app, sample)[1] == {
        'id': 20, 'name': 'Борис', 'books_taken': 1, 'returned_books': 1,
        'active_books': 0, 'total_cost': 0,
        'most_expensive_book': '', 'most_expensive_price': 0,
    }


def test_repeated_loans_count_as_separate_transactions(app, sample):
    sample['loans'].append({'book_id': 1, 'reader_id': 10, 'status': 'returned'})
    stat = readers(app, sample)[0]
    assert (stat['books_taken'], stat['returned_books'], stat['active_books']) == (4, 2, 2)
    assert stat['total_cost'] == 350


def test_equal_maximum_prices_allow_either_book(app, sample):
    sample['books'][0]['price'] = 250
    stat = readers(app, sample)[0]
    assert stat['most_expensive_price'] == 250
    assert stat['most_expensive_book'] in {'Книга А', 'Книга Б'}
    assert stat['total_cost'] == 500


def test_fractional_prices(app, sample):
    sample['books'][0]['price'] = 100.25
    sample['books'][1]['price'] = 250.50
    assert readers(app, sample)[0]['total_cost'] == pytest.approx(350.75)


@pytest.mark.xfail(strict=True, reason='LIB-01: active zero-price book has no title in the maximum')
def test_zero_price_active_book_keeps_its_title(app, sample):
    # Boundary assumption: price=0 is allowed; the assignment sets no lower bound.
    sample['books'] = [dict(sample['books'][0], price=0)]
    sample['loans'] = [{'book_id': 1, 'reader_id': 10, 'status': 'active'}]
    stat = readers(app, sample)[0]
    assert stat['active_books'] == 1
    assert stat['total_cost'] == 0
    assert stat['most_expensive_book'] == 'Книга А'


def test_no_readers(app, sample):
    sample['readers'] = []
    sample['loans'] = []
    assert readers(app, sample) == []


def test_reader_statistics_do_not_depend_on_loan_order(app, sample):
    expected = readers(app, sample)
    sample['loans'].reverse()
    assert readers(app, sample) == expected


def test_statistics_do_not_mutate_input(app, sample):
    original = deepcopy(sample)
    readers(app, sample)
    books(app, sample)
    assert sample == original


def test_genre_totals_include_unborrowed_books(app, sample):
    result = books(app, sample)
    assert result[0] == {'роман', 'фантастика'}
    assert result[1] == {
        'роман': {'book_count': 2, 'total_value': 800, 'popularity': 2},
        'фантастика': {'book_count': 1, 'total_value': 250, 'popularity': 2},
    }


def test_popularity_counts_active_and_returned_loans(app, sample):
    assert books(app, sample)[2:4] == (2, 2)


def test_all_genres_reader_and_common_genres(app, sample):
    result = books(app, sample)
    assert result[4] == {10}
    assert result[5] == set()  # Вера has no loans


def test_common_genres_for_all_readers(app, sample):
    sample['readers'] = sample['readers'][:2]
    assert books(app, sample)[5] == {'фантастика'}


def test_equal_popularity_does_not_require_a_specific_tiebreak(app, sample):
    sample['loans'] = [sample['loans'][0], sample['loans'][1]]
    result = books(app, sample)
    assert result[2] in {1, 2}
    assert result[3] == 1


def test_no_loans_gives_zero_popularity_and_no_common_genres(app, sample):
    sample['loans'] = []
    result = books(app, sample)
    assert all(stat['popularity'] == 0 for stat in result[1].values())
    assert result[4] == set()
    assert result[5] == set()
    # Selection of a "most popular" book without loans is unspecified; not asserted.


def test_empty_book_collection(app):
    result = books(app, {'books': [], 'readers': [], 'loans': []})
    assert result[0] == set()
    assert result[1] == {}
    assert result[2] is None
    assert result[4:] == (set(), set())


def test_one_book_one_reader(app, sample):
    sample['books'] = sample['books'][:1]
    sample['readers'] = sample['readers'][:1]
    sample['loans'] = sample['loans'][:1]
    result = books(app, sample)
    assert result == (
        {'роман'}, {'роман': {'book_count': 1, 'total_value': 100, 'popularity': 1}},
        1, 1, {10}, {'роман'},
    )
