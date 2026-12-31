from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.hashers import make_password
from django.contrib.auth.views import LogoutView
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from .forms import CodeForm, PhoneForm, SignupForm
from .models import User
from .services import OTPError, request_code, verify_code


class AccountLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if request.headers.get('X-Logout-Ajax') == '1':
            return JsonResponse({'redirect': getattr(response, 'url', reverse('core:home'))})
        return response

def finish_login(request, user):
    next_url = request.session.pop('auth_next', '')
    request.session.pop('otp', None)
    request.session.pop('signup', None)
    if not user.is_active:
        messages.error(request, 'این حساب غیرفعال است.')
        return redirect('accounts:login')
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    guest_favorites = request.session.pop('favorite_ads', [])
    if guest_favorites:
        from core.models import Advertisement, Favorite
        Favorite.objects.bulk_create([
            Favorite(user=user, advertisement_id=pk)
            for pk in Advertisement.objects.filter(pk__in=guest_favorites, status=Advertisement.Status.APPROVED).values_list('pk', flat=True)
        ], ignore_conflicts=True)
    messages.success(request, 'با موفقیت وارد حساب خود شدید.')
    if url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        try:
            resolve(unquote(urlsplit(next_url).path) or '/')
        except Resolver404:
            next_url = ''
    else:
        next_url = ''
    destination = next_url or reverse('core:home')
    if request.headers.get('X-Login-Ajax') == '1':
        return JsonResponse({'redirect': destination})
    return redirect(destination)

@never_cache
@sensitive_post_parameters('code')
@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')
    if request.method == 'GET' and ('start' in request.GET or 'next' in request.GET):
        request.session.pop('otp', None)
        request.session.pop('signup', None)
        request.session.pop('auth_next', None)
    if request.method == 'GET' and 'next' in request.GET:
        next_url = request.GET['next']
        request.session['auth_next'] = next_url if url_has_allowed_host_and_scheme(
            next_url, {request.get_host()}, require_https=request.is_secure()) else ''
    otp = request.session.get('otp')
    signup = request.session.get('signup')
    now = timezone.now().timestamp()
    if request.method == 'GET' and otp and otp['expires'] <= now:
        request.session.pop('otp', None)
        otp = None
    if signup and signup['expires'] <= now:
        request.session.pop('signup', None)
        signup = None
    form = SignupForm() if signup else CodeForm() if otp else PhoneForm()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'change':
            request.session.pop('otp', None)
            request.session.pop('signup', None)
            return redirect('accounts:login')
        if action == 'request' and not otp and not signup:
            form = PhoneForm(request.POST)
            if form.is_valid():
                try:
                    challenge = request_code(form.cleaned_data['phone'], request.META.get('REMOTE_ADDR'))
                except OTPError as exc:
                    messages.error(request, str(exc))
                else:
                    request.session['otp'] = {'phone': challenge.phone, 'token': str(challenge.token), 'expires': challenge.expires_at.timestamp()}
                    messages.success(request, 'کد تأیید ارسال شد.')
                    return redirect('accounts:login')
        elif action == 'resend' and otp and not signup:
            try:
                challenge = request_code(otp['phone'], request.META.get('REMOTE_ADDR'))
            except OTPError as exc:
                messages.error(request, str(exc))
            else:
                request.session['otp'] = {'phone': challenge.phone, 'token': str(challenge.token), 'expires': challenge.expires_at.timestamp()}
                messages.success(request, 'کد جدید ارسال شد.')
            return redirect('accounts:login')
        elif action == 'verify' and otp and not signup:
            form = CodeForm(request.POST)
            if form.is_valid():
                try:
                    verify_code(otp['phone'], otp['token'], form.cleaned_data['code'])
                except OTPError as exc:
                    messages.error(request, str(exc))
                    form = CodeForm()
                else:
                    user = User.objects.filter(phone=otp['phone']).first()
                    if user:
                        return finish_login(request, user)
                    request.session.cycle_key()
                    request.session.pop('otp', None)
                    request.session['signup'] = {'phone': otp['phone'], 'expires': now + settings.OTP_SIGNUP_TTL_SECONDS}
                    return redirect('accounts:login')
        elif action == 'signup' and signup:
            form = SignupForm(request.POST)
            if form.is_valid():
                user, _ = User.objects.get_or_create(phone=signup['phone'], defaults={**form.cleaned_data, 'password': make_password(None)})
                return finish_login(request, user)
        else:
            messages.error(request, 'درخواست معتبر نیست. دوباره تلاش کنید.')
    return render(request, 'accounts/login.html', {'form': form, 'otp': otp, 'signup': signup})
