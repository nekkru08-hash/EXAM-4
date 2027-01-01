import secrets

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db.models import Count
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import TemplateView, UpdateView, ListView

from .forms import RegisterForm, CodeForm, LoginForm, ForgotPasswordForm, ResetPasswordForm, ProfileForm
from .models import User, EmailCode


# sozdaet novyy kod i otpravlyaet ego na pochtu
def send_code(user):
    user.codes.all().delete()
    code = str(secrets.randbelow(900000) + 100000)
    EmailCode.objects.create(user=user, code=code)
    send_mail('Код StockFlow', f'Ваш код: {code}', None, [user.email])


# registraciya: sozdaet ne aktivnogo polzovatelya i shlet kod
def register(request):
    if request.method != 'POST':
        return render(request, 'accounts/register.html', {'form': RegisterForm()})

    form = RegisterForm(request.POST)
    if not form.is_valid():
        return render(request, 'accounts/register.html', {'form': form})

    user = User.objects.create_user(
        username=form.cleaned_data['username'],
        email=form.cleaned_data['email'],
        password=form.cleaned_data['password1'],
        is_active=False,
    )
    send_code(user)
    return redirect('verify-code', user.pk)


# vvod koda: esli kod vernyy, polzovatel stanovitsya aktivnym i vhodit
def verify_code(request, pk):
    user = get_object_or_404(User, pk=pk, is_active=False)

    if request.method != 'POST':
        return render(request, 'accounts/verify_code.html', {'form': CodeForm(), 'person': user})

    form = CodeForm(request.POST)
    if not form.is_valid():
        return render(request, 'accounts/verify_code.html', {'form': form, 'person': user})

    found = user.codes.filter(code=form.cleaned_data['code']).exists()
    if not found:
        form.add_error('code', 'Неверный код')
        return render(request, 'accounts/verify_code.html', {'form': form, 'person': user})

    user.is_active = True
    user.save()
    user.codes.all().delete()
    login(request, user)
    return redirect('dashboard')


# otpravit kod eshe raz
def resend_code(request, pk):
    user = get_object_or_404(User, pk=pk, is_active=False)
    if request.method == 'POST':
        send_code(user)
    return redirect('verify-code', user.pk)


# vhod
def login_view(request):
    if request.method != 'POST':
        return render(request, 'accounts/login.html', {'form': LoginForm()})

    form = LoginForm(request.POST)
    if not form.is_valid():
        return render(request, 'accounts/login.html', {'form': form})

    user = authenticate(request, username=form.cleaned_data['login'], password=form.cleaned_data['password'])
    if user is None:
        form.add_error(None, 'Неверная почта, логин или пароль')
        return render(request, 'accounts/login.html', {'form': form})

    login(request, user)
    return redirect('dashboard')


# vyhod
def logout_view(request):
    if request.method == 'POST':
        logout(request)
    return redirect('login')


# zabyli parol: shlet kod na pochtu
def forgot_password(request):
    if request.method != 'POST':
        return render(request, 'accounts/forgot_password.html', {'form': ForgotPasswordForm()})

    form = ForgotPasswordForm(request.POST)
    if not form.is_valid():
        return render(request, 'accounts/forgot_password.html', {'form': form})

    user = User.objects.filter(email__iexact=form.cleaned_data['email'], is_active=True).first()
    if user is None:
        form.add_error('email', 'Нет активного пользователя с этой почтой')
        return render(request, 'accounts/forgot_password.html', {'form': form})

    send_code(user)
    return redirect('reset-password', user.pk)


# novyy parol: nuzhen kod s pochty
def reset_password(request, pk):
    user = get_object_or_404(User, pk=pk, is_active=True)

    if request.method != 'POST':
        return render(request, 'accounts/reset_password.html', {'form': ResetPasswordForm()})

    form = ResetPasswordForm(request.POST)
    if not form.is_valid():
        return render(request, 'accounts/reset_password.html', {'form': form})

    found = user.codes.filter(code=form.cleaned_data['code']).exists()
    if not found:
        form.add_error('code', 'Неверный код')
        return render(request, 'accounts/reset_password.html', {'form': form})

    user.set_password(form.cleaned_data['password1'])
    user.save()
    user.codes.all().delete()
    return redirect('login')


# moy profil i skolko dvizheniy ya sdelal
class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.now().date()
        movements = self.request.user.movements.all()
        context['today_count'] = movements.filter(created_at__date=today).count()
        context['month_count'] = movements.filter(created_at__year=today.year, created_at__month=today.month).count()
        return context


# izmenit svoy profil
class ProfileEditView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = 'accounts/profile_form.html'
    success_url = reverse_lazy('profile')

    def get_object(self, queryset=None):
        return self.request.user


# spisok moih prav
class MyPermissionsView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/my_permissions.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['all_perms'] = sorted(self.request.user.get_all_permissions())
        return context


# stranica Team: vse lyudi i ih roli
class TeamView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'stock.manage_team'
    model = User
    template_name = 'accounts/team.html'

    def get_queryset(self):
        return User.objects.prefetch_related('groups').order_by('username')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['groups'] = Group.objects.annotate(total=Count('user')).order_by('name')
        return context


# dat cheloveku rol (sebe nelzya)
@login_required
@permission_required('stock.manage_team', raise_exception=True)
def team_role(request, pk):
    member = get_object_or_404(User, pk=pk)

    if request.method != 'POST':
        return redirect('team')

    if member == request.user:
        raise PermissionDenied

    member.groups.clear()
    group_name = request.POST.get('group', '')
    if group_name:
        group = get_object_or_404(Group, name=group_name)
        member.groups.add(group)

    return redirect('team')
