from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from catalog.selection import parse_tour_ids, published_tours, selected_published_tours

from .forms import InquiryForm
from .models import Inquiry
from .services import create_inquiry


@require_http_methods(["GET", "HEAD", "POST"])
def inquiry_create_view(request):
    selected_tours = []

    if request.method == "POST":
        form = InquiryForm(data=request.POST)
        raw_ids = request.POST.getlist("ids")
        ids = parse_tour_ids(raw_ids)
        selected_tours = selected_published_tours(ids)

        if len(selected_tours) != len(raw_ids):
            form.add_error(None, "Проверьте выбор туров. Некоторые варианты недоступны или указаны повторно.")

        if form.is_valid():
            create_inquiry(form, Inquiry.Source.SELECTION, selected_tours)
            return redirect("inquiries:success")
    else:
        form = InquiryForm()

    context = {
        "form": form,
        "show_favorites_picker": True,
        "selected_tour_ids": [tour.pk for tour in selected_tours],
    }
    return render(request, "inquiries/inquiry_form.html", context)

def inquiry_success_view(request):
    return render(request, "inquiries/inquiry_success.html")

@require_http_methods(["GET", "HEAD", "POST"])
def tour_inquiry_create_view(request, slug):
    tour = get_object_or_404(published_tours(), slug=slug)
    
    if request.method == "POST":
        form = InquiryForm(data=request.POST)
        if form.is_valid():
            create_inquiry(form, Inquiry.Source.TOUR, [tour])
            return redirect("inquiries:success")
    else:
        form = InquiryForm()

    return render(request, "inquiries/inquiry_form.html", {"form": form, "tour": tour})

@require_http_methods(["GET", "HEAD", "POST"])
def favorites_inquiry_create_view(request):
    if request.method == "POST":
        data = request.POST
    else:
        data = request.GET

    raw_ids = data.getlist("ids")

    ids = parse_tour_ids(raw_ids)

    if not ids or len(ids) != len(raw_ids):
        return render(request, "inquiries/inquiry_form.html", {"selection_error": "Выберите хотя бы один тур в избранном и повторите попытку."}, status=400)

    selected_tours = selected_published_tours(ids)

    if len(selected_tours) != len(ids):
        return render(request, "inquiries/inquiry_form.html", {"selection_error": "Один или несколько выбранных туров больше недоступны."}, status=400)

    if request.method == "POST":
        form = InquiryForm(request.POST)

        if form.is_valid():
            create_inquiry(form, Inquiry.Source.FAVORITES, selected_tours)
            return redirect("inquiries:success")
    else:
        form = InquiryForm()

    return render(request, "inquiries/inquiry_form.html", {"form": form, "selected_tours": selected_tours})
