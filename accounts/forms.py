from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import User


# forma registracii
class RegisterForm(forms.Form):
    username = forms.CharField(label='Логин', max_length=150)
    email = forms.EmailField(label='Почта')
    password1 = forms.CharField(label='Пароль', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Пароль ещё раз', widget=forms.PasswordInput)

    # proveryaet, chto login svoboden
    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('Этот логин занят')
        return username

    # proveryaet, chto pochta svobodna
    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Эта почта уже зарегистрирована')
        return email

    # proveryaet, chto paroli odinakovye i ne slabye
    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get('password1')
        password2 = cleaned.get('password2')
        if password1 is None:
            return cleaned
        if password1 != password2:
            raise forms.ValidationError('Пароли не совпадают')
        validate_password(password1)
        return cleaned


# forma dlya koda s pochty
class CodeForm(forms.Form):
    code = forms.CharField(label='Код с почты', max_length=6)


# forma vhoda
class LoginForm(forms.Form):
    login = forms.CharField(label='Почта или логин')
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput)


# "zabyli parol": na etu pochtu pridet kod
class ForgotPasswordForm(forms.Form):
    email = forms.EmailField(label='Ваша почта')


# novyy parol po kodu s pochty
class ResetPasswordForm(forms.Form):
    code = forms.CharField(label='Код с почты', max_length=6)
    password1 = forms.CharField(label='Новый пароль', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Новый пароль ещё раз', widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get('password1')
        password2 = cleaned.get('password2')
        if password1 is None:
            return cleaned
        if password1 != password2:
            raise forms.ValidationError('Пароли не совпадают')
        validate_password(password1)
        return cleaned


# izmenit svoy profil
class ProfileForm(forms.ModelForm):

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'phone', 'avatar', 'position']
        labels = {
            'first_name': 'Имя',
            'last_name': 'Фамилия',
            'phone': 'Телефон (+998XXXXXXXXX)',
            'avatar': 'Аватар',
            'position': 'Должность',
        }

    # telefon: pusto ili +998 i 9 cifr
    def clean_phone(self):
        phone = self.cleaned_data['phone']
        if phone == '':
            return phone
        if not phone.startswith('+998'):
            raise forms.ValidationError('Телефон должен начинаться с +998')
        if len(phone) != 13:
            raise forms.ValidationError('Нужно 13 символов: +998 и 9 цифр')
        return phone
