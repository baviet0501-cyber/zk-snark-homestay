from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError

from django.forms import FileInput, EmailInput, TextInput, PasswordInput
from userauths.models import Profile, User


class UserRegisterForm(UserCreationForm):
    full_name = forms.CharField(
        label=_("Họ và tên"),
        max_length=100,
        required=True,
        widget=TextInput(attrs={
            "class": "with-border",
            "placeholder": _("Họ và tên"),
            "autocomplete": "name",
        }),
    )
    username = forms.CharField(
        label=_("Tên đăng nhập"),
        max_length=100,
        required=True,
        widget=TextInput(attrs={
            "class": "with-border",
            "placeholder": _("Tên đăng nhập"),
            "autocomplete": "username",
        }),
    )
    email = forms.EmailField(
        label=_("Email"),
        required=True,
        widget=EmailInput(attrs={
            "class": "with-border",
            "placeholder": _("Địa chỉ email"),
            "autocomplete": "email",
        }),
    )
    password1 = forms.CharField(
        label=_("Mật khẩu"),
        required=True,
        widget=PasswordInput(attrs={
            "class": "with-border",
            "placeholder": _("Mật khẩu"),
            "autocomplete": "new-password",
        }),
        help_text=_("Tối thiểu 8 ký tự, nên có chữ hoa, số và ký tự đặc biệt."),
    )
    password2 = forms.CharField(
        label=_("Nhập lại mật khẩu"),
        required=True,
        widget=PasswordInput(attrs={
            "class": "with-border",
            "placeholder": _("Nhập lại mật khẩu"),
            "autocomplete": "new-password",
        }),
    )

    class Meta:
        model = User  
        fields = ["full_name", "username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(_("Email này đã được sử dụng."))
        return email


class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField(
        label=_("Email"),
        widget=EmailInput(attrs={
            "class": "with-border",
            "placeholder": _("Địa chỉ email"),
            "autocomplete": "email",
        })
    )

    class Meta:
        model = User
        fields = ["email"]

    def clean_email(self):
        email = self.cleaned_data.get("email")
        qs = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(_("Email này đã được sử dụng."))
        return email


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = [
            "image", "full_name", "phone", "gender", "country",
            "city", "state", "address", "identity_type",
            "identity_image", "facebook", "twitter",
        ]
        labels = {
            "image": _("Ảnh đại diện"),
            "full_name": _("Họ và tên"),
            "phone": _("Số điện thoại"),
            "gender": _("Giới tính"),
            "country": _("Quốc gia"),
            "city": _("Thành phố"),
            "state": _("Tỉnh"),
            "address": _("Địa chỉ"),
            "identity_type": _("Loại giấy tờ"),
            "identity_image": _("Ảnh giấy tờ"),
            "facebook": _("Facebook"),
            "twitter": _("Twitter / X"),
        }
        widgets = {
            "image": FileInput(attrs={"onchange": "loadFile(event)", "class": "upload"}),
        }
