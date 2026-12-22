from django.urls import path

from . import views

urlpatterns = [
    # Book — HTML
    path('books/', views.BookListView.as_view(), name='book_list'),
    path('books/new/', views.BookCreateView.as_view(), name='book_new'),
    path('books/<int:book_id>/', views.BookView.as_view(), name='book_detail'),
    path('books/<int:book_id>/edit/', views.BookEditView.as_view(), name='book_edit'),

    # Author — JSON API
    path('authors/', views.AuthorListCreateView.as_view(), name='author_list'),
    path('authors/<int:author_id>/', views.AuthorDetailView.as_view(),
         name='author_detail'),
]