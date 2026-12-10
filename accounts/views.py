from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_safe

from .forms import ProfileForm, SignUpForm, UserUpdateForm
from .models import Profile


def safe_next(request):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignUpForm()
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            # The user row and its profile (made by the post_save signal) are saved together or not at all.
            with transaction.atomic():
                user = form.save()
            login(request, user)
            messages.success(request, f"Welcome to MovieSpace, {user.username}!")
            return redirect(safe_next(request) or "home")
    return render(request, "accounts/signup.html", {"form": form, "next": safe_next(request) or ""})


class SiteLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f"Welcome back, {form.get_user().username}!")
        return super().form_valid(form)


class SiteLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.success(request, "You have been logged out.")
        return response


@require_safe
def profile(request, username):
    owner = get_object_or_404(get_user_model().objects.select_related("profile"), username=username)
    profile, _ = Profile.objects.get_or_create(user=owner)
    return render(request, "accounts/profile.html", {
        "owner": owner,
        "profile": profile,
        "reviews": owner.reviews.select_related("movie"),
        "is_owner": request.user == owner,
        "bookmarks": owner.bookmarks.select_related("movie") if request.user == owner else None,
    })


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    user_form = UserUpdateForm(instance=request.user)
    profile_form = ProfileForm(instance=profile)
    if request.method == "POST":
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            # Save the User and Profile rows as one unit: if either write fails, neither is kept.
            with transaction.atomic():
                user_form.save()
                profile_form.save()
            messages.success(request, "Profile updated.")
            return redirect(profile)
    return render(request, "accounts/profile_edit.html", {
        "user_form": user_form,
        "profile_form": profile_form,
        "profile": profile,
    })
