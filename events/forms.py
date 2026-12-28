from django import forms
from django.contrib.auth import get_user_model
from django.core.validators import RegexValidator

from .models import Review


class ShareEventForm(forms.Form):
    """Форма «Поделиться мероприятием»: отправка ссылки другу на e-mail."""

    name = forms.CharField(label="Ваше имя", max_length=80)
    email = forms.EmailField(label="E-mail получателя")
    comments = forms.CharField(
        label="Комментарий", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )


class ReviewForm(forms.ModelForm):
    """Отзыв к мероприятию: оценка 1–5 и текст."""

    class Meta:
        model = Review
        fields = ["rating", "text"]
        widgets = {
            "rating": forms.Select(choices=[(i, f"{i} из 5") for i in range(5, 0, -1)]),
            "text": forms.Textarea(attrs={"rows": 4, "placeholder": "Как прошло мероприятие?"}),
        }
        labels = {"rating": "Оценка", "text": "Отзыв"}


class StudentSignupForm(forms.Form):
    """Простая регистрация студента: логин, имя, e-mail, пароль."""

    username = forms.CharField(
        label="Логин",
        max_length=64,
        validators=[RegexValidator(r"^[\w.@+-]+$", "Только буквы, цифры и . @ + - _")],
    )
    first_name = forms.CharField(label="Имя", max_length=80)
    email = forms.EmailField(label="E-mail")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput, min_length=8)

    def clean_username(self):
        """Занятый логин — ошибка формы, а не IntegrityError/500 при создании."""
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Этот логин уже занят — выберите другой.")
        return username
