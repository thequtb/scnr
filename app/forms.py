"""Forms for app."""

from django import forms

from .models import Category, Product, ShiftReport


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


class ShiftReportForm(forms.ModelForm):
    """Form to submit a shift report (all fields from reports table)."""
    # Currency fields: user enters ₸, stored as cents
    reported_total = forms.DecimalField(
        label="Заявленная сумма (₸)",
        min_value=0,
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
    )
    factual_total = forms.DecimalField(
        label="Фактическая сумма (₸)",
        min_value=0,
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
    )
    pc_revenue = forms.DecimalField(
        label="Выручка ПК (₸)",
        min_value=0,
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
    )
    bar_revenue = forms.DecimalField(
        label="Выручка бара (₸)",
        min_value=0,
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
    )

    class Meta:
        model = ShiftReport
        fields = [
            "date",
            "shift_type",
            "sheet_name",
            "shift_label",
            "reported_total",
            "factual_total",
            "pc_revenue",
            "bar_revenue",
            "ps_sessions_total",
            "notes",
        ]
        widgets = {
            "date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "shift_type": forms.Select(attrs={"class": "form-select"}),
            "sheet_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Имя листа"}),
            "shift_label": forms.TextInput(attrs={"class": "form-control", "placeholder": "Смена"}),
            "ps_sessions_total": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }
        labels = {
            "date": "Дата",
            "shift_type": "Смена",
            "sheet_name": "Имя листа",
            "shift_label": "Метка смены",
            "ps_sessions_total": "Сеансы PS",
            "notes": "Заметки",
        }

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.reported_total = int(round((self.cleaned_data.get("reported_total") or 0) * 100))
        obj.factual_total = int(round((self.cleaned_data.get("factual_total") or 0) * 100))
        obj.pc_revenue = int(round((self.cleaned_data.get("pc_revenue") or 0) * 100))
        obj.bar_revenue = int(round((self.cleaned_data.get("bar_revenue") or 0) * 100))
        if commit:
            obj.save()
        return obj
