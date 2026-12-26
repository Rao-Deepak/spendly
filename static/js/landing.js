// "See how it works" video modal on the landing page

(function () {
    const modal = document.getElementById("video-modal");
    const player = document.getElementById("video-player");

    document.getElementById("video-open").addEventListener("click", function () {
        const iframe = document.createElement("iframe");
        iframe.src = modal.dataset.videoUrl;
        iframe.title = "How Spendly works";
        iframe.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
        iframe.allowFullscreen = true;
        // YouTube refuses to play embeds that send no referrer
        iframe.referrerPolicy = "strict-origin-when-cross-origin";
        player.replaceChildren(iframe);
        modal.showModal();
    });

    document.getElementById("video-close").addEventListener("click", function () {
        modal.close();
    });

    // The content fills the dialog, so a click on the dialog itself is on the backdrop
    modal.addEventListener("click", function (event) {
        if (event.target === modal) modal.close();
    });

    // Runs however the modal closes (button, outside click or Esc);
    // removing the player is what stops the video
    modal.addEventListener("close", function () {
        player.replaceChildren();
    });
})();

// Practice list in the "Track expenses easily" section. It lives only in the page.

(function () {
    const form = document.getElementById("practice-form");
    const title = document.getElementById("practice-form-title");
    const amount = document.getElementById("practice-amount");
    const description = document.getElementById("practice-description");
    const error = document.getElementById("practice-error");
    const save = document.getElementById("practice-save");
    const cancel = document.getElementById("practice-cancel");
    const list = document.getElementById("practice-list");
    const status = document.getElementById("practice-status");
    const template = document.getElementById("practice-row");
    const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
    let editing = null; // the row being edited, or null when adding

    function categoryInput(name) {
        return form.querySelector('input[value="' + name + '"]');
    }

    function showError(message) {
        error.textContent = message;
        error.hidden = !message;
        amount.toggleAttribute("aria-invalid", Boolean(message));
    }

    // Same rules as parse_amount() in app.py
    function amountError(text) {
        const value = Number(text);
        if (!text || Number.isNaN(value)) return "Enter an amount, such as 250 or 99.50.";
        if (value <= 0) return "Amount must be more than zero.";
        if (value > 99999999.99) return "Amount can't be more than ₹9,99,99,999.99.";
        if (!/^\d*\.?\d{0,2}$/.test(text)) return "Use at most two decimal places.";
        return "";
    }

    function setMode(row) {
        if (editing) editing.classList.remove("is-editing");
        editing = row;
        if (row) row.classList.add("is-editing");
        title.textContent = row ? "Edit this expense" : "Add a practice expense";
        save.textContent = row ? "Save changes" : "Add to list";
        cancel.hidden = !row;
        showError("");
    }

    function fillRow(row, value, category, text) {
        const name = text || category;
        row.dataset.amount = value;
        row.dataset.category = category;
        row.dataset.description = text;
        row.querySelector(".entry-title").textContent = name;
        row.querySelector(".entry-meta").textContent = category;
        row.querySelector(".amount").textContent = rupees.format(value);
        const icon = categoryInput(category).parentElement.querySelector("svg").cloneNode(true);
        row.querySelector(".entry-icon").replaceChildren(icon);
        row.querySelector("[data-action=edit]").setAttribute("aria-label", "Edit " + name);
        row.querySelector("[data-action=delete]").setAttribute("aria-label", "Delete " + name);
    }

    function report(message) {
        let total = 0;
        for (const row of list.children) total += Number(row.dataset.amount);
        document.getElementById("practice-total").textContent = rupees.format(total);
        status.textContent = list.children.length ? message : message + " The list is empty now.";
    }

    form.addEventListener("submit", function (event) {
        event.preventDefault();
        event.stopPropagation(); // main.js would show a loading button for a page change
        const text = amount.value.replaceAll(",", "").trim();
        const message = amountError(text);
        showError(message);
        if (message) {
            amount.focus();
            return;
        }
        const row = editing || template.content.firstElementChild.cloneNode(true);
        const category = form.querySelector("input[type=radio]:checked").value;
        fillRow(row, Number(text), category, description.value.trim());
        if (!editing) list.prepend(row);
        report((editing ? "Updated " : "Added ") + rupees.format(Number(text)) + " for " + category + ".");
        form.reset();
        setMode(null);
    });

    cancel.addEventListener("click", function () {
        form.reset();
        setMode(null);
    });

    list.addEventListener("click", function (event) {
        const button = event.target.closest("[data-action]");
        if (!button) return;
        const row = button.closest("li");
        if (button.dataset.action === "edit") {
            setMode(row);
            amount.value = Number(row.dataset.amount).toFixed(2);
            categoryInput(row.dataset.category).checked = true;
            // The first rows come from the server, with the description only as text
            description.value = row.dataset.description ?? row.querySelector(".entry-title").textContent;
            amount.focus();
            return;
        }
        if (row === editing) cancel.click();
        const name = row.querySelector(".entry-title").textContent;
        row.remove();
        report("Deleted " + name + ".");
        // The focused button is gone, so keep keyboard users in the list
        (list.querySelector("[data-action=delete]") || amount).focus();
    });
})();
