import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView, CreateView

from .forms import BookForm
from .models import Author, Book


# ---------------------------------------------------------------------------
# Book — HTML (CBV)
# ---------------------------------------------------------------------------

class BookListView(ListView):
    model = Book
    template_name = 'library/book_list.html'
    context_object_name = 'books'
    queryset = Book.objects.select_related('author').prefetch_related('genres')


class BookCreateView(CreateView):
    model = Book
    form_class = BookForm
    template_name = 'library/book_form.html'
    success_url = '/books/'


class BookView(View):
    """GET — детальная страница, POST — обновление, DELETE — удаление."""

    def get(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id)
        return render(request, 'library/book_detail.html', {'book': book})

    def post(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id)

        # Удаление через HTML-форму (_method=DELETE)
        if request.POST.get('_method') == 'DELETE':
            book.delete()
            return redirect('book_list')

        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            form.save()
            return redirect('book_detail', book_id=book.id)
        return render(request, 'library/book_form.html', {'form': form})

    def delete(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id)
        book.delete()
        return JsonResponse({'status': 'deleted', 'id': book_id})


class BookEditView(View):
    """GET /books/<id>/edit/ — форма редактирования."""

    def get(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id)
        form = BookForm(instance=book)
        return render(request, 'library/book_form.html', {'form': form})


# ---------------------------------------------------------------------------
# Author — JSON API (CBV)
# ---------------------------------------------------------------------------

def _parse_json(request):
    try:
        return json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return None


def _author_to_dict(author):
    return {
        'id': author.id,
        'first_name': author.first_name,
        'last_name': author.last_name,
        'bio': author.bio,
        'birth_date': author.birth_date.isoformat() if author.birth_date else None,
    }


class AuthorListCreateView(View):
    """GET /authors/ — список, POST /authors/ — создание."""

    def get(self, request):
        authors = Author.objects.all()
        return JsonResponse([_author_to_dict(a) for a in authors], safe=False)

    def post(self, request):
        data = _parse_json(request)
        if data is None:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        required = ['first_name', 'last_name']
        missing = [f for f in required if not data.get(f)]
        if missing:
            return JsonResponse(
                {'error': f'Missing fields: {", ".join(missing)}'}, status=400
            )

        author = Author.objects.create(
            first_name=data['first_name'],
            last_name=data['last_name'],
            bio=data.get('bio', ''),
            birth_date=data.get('birth_date') or None,
        )
        return JsonResponse(_author_to_dict(author), status=201)


class AuthorDetailView(View):
    """GET — получение, PUT — обновление, DELETE — удаление."""

    def get(self, request, author_id):
        author = get_object_or_404(Author, pk=author_id)
        return JsonResponse(_author_to_dict(author))

    def put(self, request, author_id):
        author = get_object_or_404(Author, pk=author_id)
        data = _parse_json(request)
        if data is None:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        required = ['first_name', 'last_name']
        missing = [f for f in required if not data.get(f)]
        if missing:
            return JsonResponse(
                {'error': f'Missing fields: {", ".join(missing)}'}, status=400
            )

        author.first_name = data['first_name']
        author.last_name = data['last_name']
        author.bio = data.get('bio', '')
        author.birth_date = data.get('birth_date') or None
        author.save()
        return JsonResponse(_author_to_dict(author))

    def delete(self, request, author_id):
        author = get_object_or_404(Author, pk=author_id)
        author.delete()
        return JsonResponse({'status': 'deleted', 'id': author_id})