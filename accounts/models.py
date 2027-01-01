from django.db import models
from django.contrib.auth.models import AbstractUser



# nash polzovatel: gotovyy ot Django + nashi polya
class User(AbstractUser):
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=13, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True)
    # dolzhnost, naprimer "Starshiy kladovshik"
    position = models.CharField(max_length=100, blank=True)


    def __str__(self):
        return self.username


# kod iz 6 cifr na pochtu: podtverdit pochtu ili smenit parol
class EmailCode(models.Model):
    # chey eto kod
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='codes')
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.username} — {self.code}'


