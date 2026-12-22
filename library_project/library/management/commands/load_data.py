from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from library.models import Author, Book, BookCoAuthor, BookGenre, Genre


AUTHORS = [
    (1, 'Аркадий', 'Стругацкий', 'Советский писатель-фантаст, сценарист.', date(1925, 8, 28)),
    (2, 'Борис', 'Стругацкий', 'Советский писатель-фантаст, переводчик.', date(1933, 4, 15)),
    (3, 'Агата', 'Кристи', 'Английская писательница, королева детектива.', date(1890, 9, 15)),
    (4, 'Стивен', 'Кинг', 'Американский писатель, «король ужасов».', date(1947, 9, 21)),
    (5, 'Михаил', 'Булгаков', 'Русский писатель, драматург, театральный режиссёр.', date(1891, 5, 15)),
]

GENRES = [
    (1, 'Фантастика', 'Литература, основанная на научных или фантастических допущениях.'),
    (2, 'Детектив', 'Произведения, в основе которых лежит расследование преступления.'),
    (3, 'Роман', 'Крупное повествовательное произведение со сложным сюжетом.'),
    (4, 'Ужасы', 'Литература, призванная вызвать у читателя чувство страха и тревоги.'),
    (5, 'Классика', 'Произведения, признанные образцовыми в мировой литературе.'),
]

BOOKS = [
    (1, 'Пикник на обочине', 1, '978-5-699-12345-6', 1972,
     'Сталкеры проникают в аномальную Зону, где остались артефакты внеземной цивилизации.', [1]),
    (2, 'Трудно быть богом', 1, '978-5-17-067890-1', 1964,
     'История землянина на другой планете, где он наблюдает за развитием средневекового общества.', [1]),
    (3, 'Убийство в «Восточном экспрессе»', 3, '978-5-04-123456-7', 1934,
     'Эркюль Пуаро расследует убийство в застрявшем в снегу поезде.', [2]),
    (4, 'Десять негритят', 3, '978-5-17-098765-4', 1939,
     'Десять незнакомцев, приглашённых на остров, умирают по стишку-считалке.', [2]),
    (5, 'Оно', 4, '978-5-389-12345-1', 1986,
     'Жители городка Дерри сталкиваются с древним злом, возвращающимся каждые 27 лет.', [4]),
    (6, 'Сияние', 4, '978-5-17-082734-0', 1977,
     'Семья смотрителя оказывается в заснеженном отеле, где на них воздействуют тёмные силы.', [4]),
    (7, 'Мастер и Маргарита', 5, '978-5-17-067891-8', 1966,
     'Фантасмагорический роман о визите дьявола в Москву и история о мастере.', [3, 5]),
    (8, 'Собачье сердце', 5, '978-5-02-123456-8', 1987,
     'Гениальный эксперимент по очеловечиванию собаки приводит к неожиданным последствиям.', [3, 5]),
    (9, 'Понедельник начинается в субботу', 1, '978-5-699-54321-0', 1965,
     'Весёлая история о работниках научно-исследовательского института магии и волшебства.', [1]),
    (10, 'Заводной апельсин', 4, '978-5-699-12340-1', 1962,
     'Мрачное антиутопическое будущее, где подростки предаются насилию.', [1]),
]


class Command(BaseCommand):
    help = 'Загружает начальные данные (авторы, жанры, книги) в 3НФ-схему'

    @transaction.atomic
    def handle(self, *args, **options):
        BookGenre.objects.all().delete()
        BookCoAuthor.objects.all().delete()
        Book.objects.all().delete()
        Author.objects.all().delete()
        Genre.objects.all().delete()

        # Жанры
        genre_map = {}
        for gid, name, desc in GENRES:
            genre_map[gid] = Genre.objects.create(id=gid, name=name, description=desc)

        # Авторы
        author_map = {}
        for aid, first, last, bio, bdate in AUTHORS:
            author_map[aid] = Author.objects.create(
                id=aid, first_name=first, last_name=last,
                bio=bio, birth_date=bdate,
            )

        # Книги + связи M2M
        for bid, title, author_id, isbn, year, summary, genre_ids in BOOKS:
            book = Book.objects.create(
                id=bid,
                title=title,
                author_id=author_id,
                isbn=isbn,
                publication_year=year,
                summary=summary,
            )
            for gid in genre_ids:
                BookGenre.objects.create(book=book, genre=genre_map[gid])

        # Сброс последовательностей
        from django.core.management.color import no_style
        from django.db import connection

        sql = connection.ops.sequence_reset_sql(
            no_style(), [Author, Genre, Book, BookGenre, BookCoAuthor]
        )
        with connection.cursor() as cursor:
            for stmt in sql:
                cursor.execute(stmt)

        self.stdout.write(self.style.SUCCESS(
            f'Загружено: {Author.objects.count()} авторов, '
            f'{Genre.objects.count()} жанров, '
            f'{Book.objects.count()} книг, '
            f'{BookGenre.objects.count()} связей книга-жанр'
        ))