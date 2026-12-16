import re
import time

from django import forms
from django.utils.translation import gettext_lazy as _
from django_otp.admin import OTPAdminAuthenticationForm
from unfold.widgets import BASE_INPUT_CLASSES, UnfoldAdminSelectWidget

URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
MIN_SUBMIT_SECONDS = 3


class ContactForm(forms.Form):
    name = forms.CharField(label=_("Name"), max_length=120)
    email = forms.EmailField(label=_("Email"))
    subject = forms.CharField(label=_("Subject"), max_length=200, required=False)
    message = forms.CharField(
        label=_("Message"), widget=forms.Textarea(attrs={"rows": 6}), max_length=5000
    )
    # Honeypot: real visitors never see or fill this field.
    website = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"})
    )
    # Time-trap: set on GET; reject bots that submit instantly.
    form_started = forms.CharField(required=False, widget=forms.HiddenInput())
    # Cloudflare Turnstile token (filled by the widget; verified server-side).
    cf_turnstile_response = forms.CharField(required=False, widget=forms.HiddenInput())

    def __init__(self, *args, remote_ip: str = "", require_turnstile: bool | None = None, **kwargs):
        from apps.core.turnstile import turnstile_enabled

        self.remote_ip = remote_ip
        self.require_turnstile = (
            turnstile_enabled() if require_turnstile is None else require_turnstile
        )
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.initial.get("form_started"):
            self.fields["form_started"].initial = str(int(time.time()))

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if URL_RE.search(name):
            raise forms.ValidationError(_("Please enter a name without links."))
        return name

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        urls = URL_RE.findall(message)
        if len(urls) >= 3:
            raise forms.ValidationError(_("Please reduce the number of links in your message."))
        return message

    def clean(self):
        from apps.core.turnstile import verify_turnstile

        cleaned = super().clean()
        started = cleaned.get("form_started") or ""
        try:
            started_at = int(started)
        except (TypeError, ValueError):
            started_at = 0
        if started_at and (time.time() - started_at) < MIN_SUBMIT_SECONDS:
            # Treat as spam rather than showing a validation error (same UX as honeypot).
            cleaned["_too_fast"] = True
        if self.require_turnstile and not cleaned.get("website") and not cleaned.get("_too_fast"):
            token = (cleaned.get("cf_turnstile_response") or "").strip()
            if not token or not verify_turnstile(token, self.remote_ip):
                # When keys are unset, verify_turnstile is a no-op success — still require a token
                # if this form instance opted into Turnstile (e.g. production keys present).
                from apps.core.turnstile import turnstile_enabled

                if not token or turnstile_enabled():
                    raise forms.ValidationError(_("Please complete the captcha and try again."))
        return cleaned

    def is_spam(self):
        data = self.cleaned_data
        return bool(data.get("website") or data.get("_too_fast"))


class PortfolioOTPAuthenticationForm(OTPAdminAuthenticationForm):
    """OTP admin login with Unfold-styled fields (borders, padding, focus rings)."""

    otp_token = forms.CharField(
        label=_("Authentication code"),
        required=False,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9]*",
                "placeholder": "123456",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].widget.attrs["autofocus"] = True
        for name in ("username", "password", "otp_token"):
            if name not in self.fields:
                continue
            existing = self.fields[name].widget.attrs.get("class", "")
            self.fields[name].widget.attrs["class"] = " ".join(
                filter(None, [existing, *BASE_INPUT_CLASSES])
            )
        if "otp_device" in self.fields:
            self.fields["otp_device"].widget = UnfoldAdminSelectWidget()
            self.fields["otp_device"].widget.attrs["class"] = " ".join(BASE_INPUT_CLASSES)
            self.fields["otp_device"].required = False
        if "otp_challenge" in self.fields:
            self.fields["otp_challenge"].widget = forms.HiddenInput()

    def _chosen_device(self, user):
        """Prefer the posted device; if none, use the user's only confirmed device."""
        device = super()._chosen_device(user)
        if device is not None or user is None:
            return device
        from django_otp import devices_for_user

        devices = list(devices_for_user(user, confirmed=True))
        if len(devices) == 1:
            return devices[0]
        return None
