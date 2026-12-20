from django import forms


class PlayerRegistrationForm(forms.Form):
    name = forms.CharField(max_length=100)