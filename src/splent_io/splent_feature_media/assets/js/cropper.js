// The image editor of the library's detail page (media/admin_detail.html):
// Cropper.js over the preview, rotate and reset, and the crop saved as a new
// media item. Cropper.js is an npm dependency (frontend/package.json) the
// bundle ships, with its stylesheet, which the SPLENT toolchain writes to
// assets/dist/cropper.css; nothing of it is vendored or served from a CDN.
import Cropper from "cropperjs";
import "cropperjs/dist/cropper.css";

(function () {
    var image = document.getElementById("media-detail-image");
    if (!image) return;

    var startBtn = document.querySelector("[data-edit-start]");
    var cancelBtn = document.querySelector("[data-edit-cancel]");
    var tools = document.querySelector("[data-edit-tools]");
    var saveBtn = document.querySelector("[data-crop-save]");
    var cropper = null;

    function start() {
        cropper = new Cropper(image, {
            viewMode: 1,
            autoCropArea: 0.8,
            background: false,
            responsive: true,
        });
        startBtn.classList.add("d-none");
        cancelBtn.classList.remove("d-none");
        tools.classList.remove("d-none");
    }

    function stop() {
        if (cropper) {
            cropper.destroy();
            cropper = null;
        }
        startBtn.classList.remove("d-none");
        cancelBtn.classList.add("d-none");
        tools.classList.add("d-none");
    }

    startBtn.addEventListener("click", start);
    cancelBtn.addEventListener("click", stop);

    document.querySelectorAll("[data-crop-rotate]").forEach(function (btn) {
        btn.addEventListener("click", function () {
            if (!cropper) return;
            var deg = parseInt(btn.getAttribute("data-crop-rotate"), 10);
            cropper.rotate(deg);
        });
    });

    var resetBtn = document.querySelector("[data-crop-reset]");
    if (resetBtn) {
        resetBtn.addEventListener("click", function () {
            if (!cropper) return;
            cropper.reset();
        });
    }

    // Save: getCroppedCanvas() bakes in BOTH rotation and crop, so the canvas
    // is the single source of truth. We export it to a Blob and POST it as
    // multipart form-data; the backend just stores the already-finished image.
    if (saveBtn) {
        saveBtn.addEventListener("click", function () {
            if (!cropper) return;
            var canvas = cropper.getCroppedCanvas();
            if (!canvas) return;

            var mime = image.src && image.src.indexOf(".png") !== -1 ? "image/png" : "image/jpeg";
            var url = saveBtn.getAttribute("data-crop-url");
            saveBtn.disabled = true;

            canvas.toBlob(function (blob) {
                if (!blob) {
                    saveBtn.disabled = false;
                    return;
                }
                var fd = new FormData();
                fd.append("image", blob, "crop");

                // SPLENT.fetch sends the page's CSRF token, which the
                // multipart body alone did not carry.
                window.SPLENT.fetch(url, { method: "POST", body: fd })
                    .then(function (resp) {
                        if (resp.redirected) {
                            window.location.href = resp.url;
                            return;
                        }
                        if (!resp.ok) throw new Error("Crop failed");
                        return resp.json().then(function (data) {
                            window.location.href = data.url || url;
                        });
                    })
                    .catch(function () {
                        saveBtn.disabled = false;
                        // The page's own words, in its language (data-crop-error).
                        window.alert(saveBtn.getAttribute("data-crop-error"));
                    });
            }, mime);
        });
    }
})();
