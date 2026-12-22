from django.db import models


class Author(models.Model):
    first_name = models.CharField('Имя', max_length=100)
    last_name = models.CharField('Фамилия', max_length=100)
    bio = models.TextField('Биография', blank=True)
    birth_date = models.DateField('Дата рождения', null=True, blank=True)

    class Meta:
        verbose_name = 'Автор'
        verbose_name_plural = 'Авторы'
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f'{self.last_name} {self.first_name}'


class Genre(models.Model):
    name = models.CharField('Название', max_length=100, unique=True)
    description = models.TextField('Описание', blank=True)

    class Meta:
        verbose_name = 'Жанр'
        verbose_name_plural = 'Жанры'
        ordering = ['name']

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField('Название', max_length=255)
    author = models.ForeignKey(
        Author,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='books',
        verbose_name='Автор',
    )
    isbn = models.CharField('ISBN', max_length=20, unique=True)
    publication_year = models.IntegerField('Год публикации')
    summary = models.TextField('Краткое описание', blank=True)

    # M2M через промежуточные таблицы — 3НФ
    genres = models.ManyToManyField(
        Genre,
        through='BookGenre',
        related_name='books',
        verbose_name='Жанры',
    )
    co_authors = models.ManyToManyField(
        Author,
        through='BookCoAuthor',
        related_name='co_authored_books',
        verbose_name='Соавторы',
    )

    class Meta:
        verbose_name = 'Книга'
        verbose_name_plural = 'Книги'
        ordering = ['title']

    def __str__(self):
        return self.title


class BookGenre(models.Model):
    """Промежуточная таблица Book ↔ Genre (3НФ)."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    genre = models.ForeignKey(Genre, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Жанр книги'
        verbose_name_plural = 'Жанры книг'
        constraints = [
            models.UniqueConstraint(fields=['book', 'genre'], name='unique_book_genre'),
        ]

    def __str__(self):
        return f'{self.book} — {self.genre}'


class BookCoAuthor(models.Model):
    """Промежуточная таблица Book ↔ Author (соавторы)."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Соавтор книги'
        verbose_name_plural = 'Соавторы книг'
        constraints = [
            models.UniqueConstraint(fields=['book', 'author'], name='unique_book_coauthor'),
        ]

    def __str__(self):
        return f'{self.book} — {self.author}'