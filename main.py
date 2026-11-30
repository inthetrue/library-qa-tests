import json




def load_data(file_name: str) -> dict:
    """
    Загружает данные из JSON-файла.

    :param file_name: имя JSON-файла
    :return: данные библиотеки
    :rtype: dict
    """
    with open(file_name, 'r', encoding='utf-8') as file:
        return json.load(file)


def make_indexes(items: list) -> dict:
    """
    Создаёт словарь для поиска элементов по идентификатору.

    :param items: список книг или читателей
    :return: словарь с идентификаторами в качестве ключей
    :rtype: dict
    """
    result = {}
    for item in items:
        result[item['id']] = item
    return result




def get_reader_statistics(readers: list, loans: list,
                          books_by_id: dict) -> list:
    """
    Считает статистику выдач для каждого читателя.

    :param readers: список читателей
    :param loans: список выдач
    :param books_by_id: книги, доступные по идентификатору
    :return: список статистики читателей
    :rtype: list
    """
    statistics = []

    for reader in readers:
        reader_stat = {
            'id': reader['id'],
            'name': reader['name'],
            'books_taken': 0,
            'returned_books': 0,
            'active_books': 0,
            'total_cost': 0,
            'most_expensive_book': '',
            'most_expensive_price': 0
        }

        for loan in loans:
            if loan['reader_id'] == reader['id']:
                reader_stat['books_taken'] += 1
                book = books_by_id[loan['book_id']]

                if loan['status'] == 'returned':
                    reader_stat['returned_books'] += 1

                if loan['status'] == 'active':
                    reader_stat['active_books'] += 1
                    reader_stat['total_cost'] += book['price']

                    if book['price'] > reader_stat['most_expensive_price']:
                        reader_stat['most_expensive_price'] = book['price']
                        reader_stat['most_expensive_book'] = book['title']

        statistics.append(reader_stat)

    return statistics




def get_book_statistics(books: list, loans: list, readers: list,
                        books_by_id: dict) -> tuple:
    """
    Считает статистику по жанрам, авторам и популярности книг.

    :param books: список книг
    :param loans: список выдач
    :param readers: список читателей
    :param books_by_id: книги, доступные по идентификатору
    :return: статистика книжного фонда
    :rtype: tuple
    """
    genres = set()
    genre_statistics = {}
    book_popularity = {}
    genres_by_reader = {}

    for reader in readers:
        genres_by_reader[reader['id']] = set()

    for book in books:
        genre = book['genre']
        genres.add(genre)

        if genre not in genre_statistics:
            genre_statistics[genre] = {
                'book_count': 0,
                'total_value': 0,
                'popularity': 0
            }
        genre_statistics[genre]['book_count'] += 1
        genre_statistics[genre]['total_value'] += book['price']
        book_popularity[book['id']] = 0

    for loan in loans:
        book = books_by_id[loan['book_id']]
        genre = book['genre']
        genre_statistics[genre]['popularity'] += 1
        book_popularity[book['id']] += 1
        genres_by_reader[loan['reader_id']].add(genre)

    popular_book_id = None
    popular_count = -1
    for book_id in book_popularity:
        if book_popularity[book_id] > popular_count:
            popular_book_id = book_id
            popular_count = book_popularity[book_id]

    readers_of_all_genres = set()
    for reader_id in genres_by_reader:
        if genres <= genres_by_reader[reader_id]:
            readers_of_all_genres.add(reader_id)

    genres_of_all_readers = set()
    if len(readers) > 0:
        genres_of_all_readers = genres_by_reader[readers[0]['id']].copy()
        for reader_id in genres_by_reader:
            genres_of_all_readers &= genres_by_reader[reader_id]

    return (genres, genre_statistics, popular_book_id, popular_count,
            readers_of_all_genres, genres_of_all_readers)


data = load_data('library.json')
books = data['books']
readers = data['readers']
loans = data['loans']

books_by_id = make_indexes(books)
readers_by_id = make_indexes(readers)

print('Книг:', len(books))
print('Читателей:', len(readers))
print('Выдач:', len(loans))

reader_statistics = get_reader_statistics(readers, loans, books_by_id)
top_readers = sorted(
    reader_statistics,
    key=lambda reader: (reader['active_books'], reader['total_cost']),
    reverse=True
)[0:5]

print('\nТоп-5 самых активных читателей:')
for number, reader in enumerate(top_readers, 1):
    print('{}. {}: {} книги (стоимостью {} руб., самая дорогая: {})'.format(
        number,
        reader['name'],
        reader['active_books'],
        reader['total_cost'],
        reader['most_expensive_book']
    ))

debtors = []
print('\nЧитатели, у которых есть книги на руках:')
for reader in reader_statistics:
    if reader['active_books'] > 0:
        debtors.append({
            'name': reader['name'],
            'books_taken': reader['books_taken'],
            'books_not_returned': reader['active_books'],
            'debt_amount': reader['total_cost']
        })
        print('- {} (взял {} книг, не вернул {})'.format(
            reader['name'],
            reader['books_taken'],
            reader['active_books']
        ))

(genres, genre_statistics, popular_book_id, popular_count,
 readers_of_all_genres, genres_of_all_readers) = \
    get_book_statistics(books, loans, readers, books_by_id)

print('\nЖанры в библиотеке:', genres)
print('\nСтатистика по жанрам:')
for number, genre in enumerate(genre_statistics, 1):
    stat = genre_statistics[genre]
    print('{}. {}: {} книг, {} руб., взяли {} раз'.format(
        number,
        genre,
        stat['book_count'],
        stat['total_value'],
        stat['popularity']
    ))

if popular_book_id is not None:
    print('\nСамая популярная книга: "{}" (взята {} раз)'.format(
        books_by_id[popular_book_id]['title'],
        popular_count
    ))

reader_names = set()
for reader_id in readers_of_all_genres:
    reader_names.add(readers_by_id[reader_id]['name'])
print('Читатели, которые брали книги каждого жанра:', reader_names)
print('Жанры, которые брали все читатели:', genres_of_all_readers)

active_loans = 0
total_debt = 0
for loan in loans:
    if loan['status'] == 'active':
        active_loans += 1
        total_debt += books_by_id[loan['book_id']]['price']



report = {
    'summary': {
        'total_books': len(books),
        'total_readers': len(readers),
        'total_loans': len(loans),
        'active_loans': active_loans,
        'total_debt': total_debt
    },
    'top_readers': [],
    'genre_statistics': genre_statistics,
    'debtors': debtors
}

for reader in top_readers:
    report['top_readers'].append({
        'name': reader['name'],
        'active_books': reader['active_books'],
        'total_cost': reader['total_cost'],
        'most_expensive_book': reader['most_expensive_book']
    })

with open('report.json', 'w', encoding='utf-8') as file:
    json.dump(report, file, indent=4, ensure_ascii=False)

print('\nОтчёт записан в report.json')

count = 0

for book in books:
    if book['author'] == 'Гоголь Н.В.':
        count += 1

print(count)