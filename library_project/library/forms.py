from django import forms
from .models import Book, Genre, Author


class BookForm(forms.ModelForm):
    genres = forms.ModelMultipleChoiceField(
        queryset=Genre.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Жанры',
    )
    co_authors = forms.ModelMultipleChoiceField(
        queryset=Author.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Соавторы',
    )

    class Meta:
        model = Book
        fields = [
            'title', 'author', 'isbn', 'publication_year',
            'genres', 'co_authors', 'summary',
        ]
        widgets = {
            'summary': forms.Textarea(attrs={'rows': 4}),
        }