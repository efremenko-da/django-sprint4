from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, UserForm
from .models import Category, Comment, Post



def get_published_posts(posts):
    return posts.filter(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    ).filter(
        Q(location__is_published=True)
        | Q(location__isnull=True)
    ).annotate(
        comment_count=Count('comments'),
    ).select_related(
        'author',
        'location',
        'category',
    ).order_by(
        '-pub_date',
    )


def index(request):
    post_list = get_published_posts(Post.objects)
    paginator = Paginator(post_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/index.html',
        {
            'post_list': page_obj,
            'page_obj': page_obj,
        },
    )


def post_detail(request, id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'location', 'category')
        .annotate(comment_count=Count('comments')),
        id=id,
    )
    is_author = request.user.is_authenticated and request.user == post.author
    if not is_author:
        if not post.is_published or post.pub_date > timezone.now():
            raise Http404()
        if post.category and not post.category.is_published:
            raise Http404()
        if post.location and not post.location.is_published:
            raise Http404()
    comments = post.comments.select_related('author').all()
    form = CommentForm()
    return render(request, 'blog/detail.html', {
        'post': post, 'comments': comments, 'form': form,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )

    post_list = get_published_posts(category.posts)
    paginator = Paginator(post_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/category.html',
        {
            'category': category,
            'post_list': page_obj,
            'page_obj': page_obj,
        },
    )


def profile(request, username):
    user = get_object_or_404(
        get_user_model(),
        username=username,
    )

    post_list = Post.objects.filter(author=user)

    if request.user != user:
        post_list = get_published_posts(post_list)
    else:
        post_list = post_list.annotate(
            comment_count=Count('comments'),
        )

    post_list = post_list.order_by('-pub_date')

    paginator = Paginator(post_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/profile.html',
        {
            'profile': user,
            'post_list': page_obj,
            'page_obj': page_obj,
        },
    )


@login_required
def create_post(request):
    form = PostForm(
        request.POST or None,
        files=request.FILES or None,
    )

    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def edit_post(request, id):
    post = get_object_or_404(Post, id=id)

    if post.author != request.user:
        return redirect('blog:post_detail', id=id)

    form = PostForm(
        request.POST or None,
        files=request.FILES or None,
        instance=post,
    )

    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id=id)

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def delete_post(request, id):
    post = get_object_or_404(Post, id=id)

    if post.author != request.user:
        return redirect('blog:post_detail', id=id)

    if request.method == 'POST':
        post.delete()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': PostForm(instance=post)},
    )


@login_required
def add_comment(request, id):
    post = get_object_or_404(Post, id=id)
    form = CommentForm(request.POST or None)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()

    return redirect('blog:post_detail', id=id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        id=comment_id,
        post_id=post_id,
    )

    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)

    form = CommentForm(
        request.POST or None,
        instance=comment,
    )

    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id=post_id)

    return render(
        request,
        'blog/comment.html',
        {
            'form': form,
            'comment': comment,
        },
    )


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        id=comment_id,
        post_id=post_id,
    )

    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id=post_id)

    return render(
        request,
        'blog/comment.html',
        {'comment': comment},
    )


def registration(request):
    form = UserCreationForm(request.POST or None)

    if form.is_valid():
        user = form.save()
        return redirect(
            'blog:profile',
            username=user.username,
        )

    return render(
        request,
        'registration/registration_form.html',
        {'form': form},
    )


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = UserForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = UserForm(instance=request.user)
    return render(request, 'blog/user.html', {'form': form})