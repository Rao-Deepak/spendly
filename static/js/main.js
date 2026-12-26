// Behaviour shared by every page

(function () {
    const root = document.documentElement;

    // Theme: the server reads this cookie, so the right colours are there from
    // the first paint. Without it the page follows the device's setting.
    document.getElementById("theme-toggle").addEventListener("click", function () {
        const dark = root.dataset.theme
            ? root.dataset.theme === "dark"
            : matchMedia("(prefers-color-scheme: dark)").matches;
        root.dataset.theme = dark ? "light" : "dark";
        document.cookie = "theme=" + root.dataset.theme + "; path=/; max-age=31536000; SameSite=Lax";
    });

    // Mobile menu
    const menuToggle = document.getElementById("menu-toggle");
    function setMenu(open) {
        menuToggle.setAttribute("aria-expanded", open);
    }
    menuToggle.addEventListener("click", function () {
        setMenu(menuToggle.getAttribute("aria-expanded") !== "true");
    });
    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && menuToggle.getAttribute("aria-expanded") === "true") {
            setMenu(false);
            menuToggle.focus();
        }
    });

    // Notifications
    document.querySelectorAll(".toast-close").forEach(function (button) {
        button.addEventListener("click", function () {
            button.parentElement.remove();
        });
    });

    // Loading state, which also stops a double click from submitting twice
    document.addEventListener("submit", function (event) {
        const button = event.target.querySelector("button[type=submit]");
        button.disabled = true;
        button.classList.add("is-loading");
    });
    // Coming back with the Back button can restore the page as it was left
    window.addEventListener("pageshow", function () {
        document.querySelectorAll(".is-loading").forEach(function (button) {
            button.disabled = false;
            button.classList.remove("is-loading");
        });
    });

    // Custom dates: the browser won't submit an end date before the start date
    const rangeForm = document.querySelector(".range-form");
    if (rangeForm) {
        const limitEnd = function () {
            rangeForm.elements.to.min = rangeForm.elements.from.value;
        };
        rangeForm.elements.from.addEventListener("change", limitEnd);
        limitEnd();
    }

    // The Back button can bring a page back with text or choices that were
    // never applied. Return the filters to the ones the list is showing.
    window.addEventListener("pageshow", function (event) {
        if (event.persisted) {
            document.querySelectorAll(".filter-form, .range-form").forEach(function (form) {
                form.reset();
            });
        }
    });
})();
