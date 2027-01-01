from django.contrib.auth.backends import ModelBackend

from .models import User


# vhod po pochte ili po loginu
class EmailOrUsername(ModelBackend):

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            return None

        if '@' in username:
            user = User.objects.filter(email__iexact=username).first()
        else:
            user = User.objects.filter(username=username).first()

        if user is None:
            return None

        if not user.check_password(password):
            return None

        if not user.is_active:
            return None

        return user
