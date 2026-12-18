const menu = document.querySelector("#mobile-menu");
const menuToggle = document.querySelector("#mobile-menu-toggle");
const currentFavoritesLink = document.querySelector('.saved-link[aria-current="page"]');

currentFavoritesLink?.addEventListener("click", (event) => {
    if (event.button === 0 && !(event.metaKey || event.ctrlKey || event.altKey || event.shiftKey)) {
        event.preventDefault();
    }
});

if (menu && menuToggle) {
    function setMenuOpen(open) {
        menu.hidden = !open;
        menuToggle.setAttribute("aria-expanded", String(open));
    }

    setMenuOpen(false);
    menu.classList.add("mobile-menu-dropdown");
    menuToggle.hidden = false;

    menuToggle.addEventListener("click", () => setMenuOpen(menu.hidden));
    document.addEventListener("pointerdown", (event) => {
        if (!menu.hidden && !menu.contains(event.target) && !menuToggle.contains(event.target)) {
            setMenuOpen(false);
        }
    });
    menu.addEventListener("click", (event) => {
        if (event.target.closest("a")) setMenuOpen(false);
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !menu.hidden) {
            setMenuOpen(false);
            menuToggle.focus();
        }
    });
    window.addEventListener("pagehide", () => setMenuOpen(false));
}

const catalogFilters = document.querySelector(".catalog-filters");
const sortControl = document.querySelector("#catalog-sort");
sortControl?.addEventListener("change", () => sortControl.form.requestSubmit());

if (catalogFilters) {
    const narrowScreen = window.matchMedia("(max-width: 46rem)");
    const adjustFilters = () => {
        catalogFilters.open =
            !narrowScreen.matches || catalogFilters.hasAttribute("data-has-errors");
    };

    adjustFilters();
    narrowScreen.addEventListener("change", adjustFilters);
}

function showPhotoUnavailable(image) {
    image.hidden = true;
    const frame = image.closest("[data-photo-frame]");
    frame.classList.add("photo-unavailable");
    const message = frame.querySelector("[data-photo-message]");
    if (message) message.hidden = false;
}

document.addEventListener("error", (event) => {
    if (event.target instanceof HTMLImageElement && event.target.hasAttribute("data-public-photo")) {
        showPhotoUnavailable(event.target);
    }
}, true);

for (const image of document.querySelectorAll("img[data-public-photo][src]")) {
    if (image.complete && !image.naturalWidth) showPhotoUnavailable(image);
}

const gallery = document.querySelector("[data-gallery]");
if (gallery) {
    const dialog = gallery.querySelector("dialog");
    const photos = [...gallery.querySelectorAll("[data-gallery-photo]")];
    const image = dialog.querySelector("[data-full-photo]");
    const frame = dialog.querySelector("[data-photo-frame]");
    const unavailableMessage = frame.querySelector("[data-photo-message]");
    const caption = dialog.querySelector("[data-caption]");
    const counter = dialog.querySelector("[data-photo-count]");
    let index = 0;

    function showPhoto(next) {
        index = (next + photos.length) % photos.length;
        image.hidden = false;
        frame.classList.remove("photo-unavailable");
        unavailableMessage.hidden = true;
        image.src = photos[index].href;
        image.alt = photos[index].dataset.alt;
        caption.textContent = image.alt;
        counter.textContent = (index + 1) + " / " + photos.length;
    }

    photos.forEach((link, i) => {
        link.addEventListener("click", (event) => {
            if (typeof dialog.showModal !== "function" || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
            event.preventDefault();
            showPhoto(i);
            dialog.showModal();
        });
    });
    dialog.querySelector("[data-next]")?.addEventListener("click", () => showPhoto(index + 1));
    dialog.querySelector("[data-previous]")?.addEventListener("click", () => showPhoto(index - 1));
    dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener("keydown", (event) => {
        if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
            event.preventDefault();
            showPhoto(index + (event.key === "ArrowRight" ? 1 : -1));
        }
    });
}

document.addEventListener("invalid", (event) => {
    const group = event.target.closest("details.preferences, details.catalog-filters");
    if (group) {
        group.open = true;
    }
}, true);

function revealLinkedField() {
    const field = document.getElementById(location.hash.slice(1));
    const group = field?.closest("details.preferences");
    if (group) {
        group.open = true;
        field.focus();
    }
}
window.addEventListener("hashchange", revealLinkedField);
revealLinkedField();
