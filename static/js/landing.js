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
