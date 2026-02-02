"""Forms for app."""

from django import forms

from .models import Category, Product


class ProductForm(forms.ModelForm):
    """Form for creating/editing a product (Marketplace)."""

    class Meta:
        model = Product
        fields = [
            "name",
            "sku",
            "description",
            "price",
            "stock_quantity",
            "active",
            "category",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "sku": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "stock_quantity": forms.NumberInput(attrs={"class": "form-control"}),
            "active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "category": forms.Select(attrs={"class": "form-control"}),
        }
