/* =========================================================
   IMAGE LIGHTBOX
   ========================================================= */

const lightbox = document.getElementById("imageLightbox");
const lightboxImage = document.getElementById("lightboxImage");
const lightboxCaption = document.getElementById("lightboxCaption");
const lightboxClose = document.getElementById("lightboxClose");
const zoomPercentage = document.getElementById("zoomPercentage");
const lightboxViewport = document.getElementById("lightboxViewport");

let zoom = 1;
let previousOverflow = "";
let previousFocus = null;

const minZoom = 0.5;
const maxZoom = 8;
const zoomStep = 0.25;


/* UPDATE IMAGE ZOOM */

function updateZoom() {

  const viewport = lightboxViewport;
  const image = lightboxImage;

  if (!image.naturalWidth || !image.naturalHeight) {
    return;
  }

  // Preserve the current viewing position
  const centerX =
    (viewport.scrollLeft + viewport.clientWidth / 2) /
    Math.max(viewport.scrollWidth, 1);

  const centerY =
    (viewport.scrollTop + viewport.clientHeight / 2) /
    Math.max(viewport.scrollHeight, 1);

  // Calculate fitted image dimensions at 100%
  const fitScale = Math.min(
    (viewport.clientWidth - 4) / image.naturalWidth,
    (viewport.clientHeight - 4) / image.naturalHeight
  );

  // Resize the actual image rather than transforming it
  image.style.transform = "none";

  image.style.width =
    Math.round(image.naturalWidth * fitScale * zoom) + "px";

  image.style.height =
    Math.round(image.naturalHeight * fitScale * zoom) + "px";

  zoomPercentage.textContent =
    Math.round(zoom * 100) + "%";

  image.classList.toggle("zoomed", zoom > 1);

  // Restore the viewing position after resizing
  viewport.scrollLeft =
    centerX * viewport.scrollWidth -
    viewport.clientWidth / 2;

  viewport.scrollTop =
    centerY * viewport.scrollHeight -
    viewport.clientHeight / 2;

}


/* OPEN LIGHTBOX */

function openLightbox(image) {

  zoom = 1;

  previousFocus = document.activeElement;
  previousOverflow = document.body.style.overflow;

  lightboxImage.src = image.currentSrc || image.src;
  lightboxImage.alt = image.alt;

  const figure = image.closest("figure");
  const caption = figure?.querySelector("figcaption");

  lightboxCaption.textContent =
    caption?.textContent.trim() || image.alt;

  lightbox.classList.add("active");
  lightbox.setAttribute("aria-hidden", "false");

  document.body.style.overflow = "hidden";

  updateZoom();
  lightboxClose.focus();

}


/* CLOSE LIGHTBOX */

function closeLightbox() {

  lightbox.classList.remove("active");
  lightbox.setAttribute("aria-hidden", "true");

  document.body.style.overflow = previousOverflow;

  zoom = 1;
  updateZoom();

  previousFocus?.focus();

}


/* REGISTER ARTWORK IMAGES */

document.querySelectorAll(".artwork-grid img")
  .forEach(image => {

    image.tabIndex = 0;

    image.addEventListener("click", () => {
      openLightbox(image);
    });

    image.addEventListener("keydown", event => {

      if (event.key === "Enter" || event.key === " ") {

        event.preventDefault();
        openLightbox(image);

      }

    });

  });


/* CLICK IMAGE TO TOGGLE ZOOM */

lightboxImage.addEventListener("click", () => {

  zoom = zoom > 1 ? 1 : 2;

  updateZoom();

});


/* MOUSE WHEEL ZOOM */

lightbox.addEventListener("wheel", event => {

  if (!lightbox.classList.contains("active")) return;

  event.preventDefault();

  if (event.deltaY < 0) {

    zoom = Math.min(maxZoom, zoom + zoomStep);

  } else {

    zoom = Math.max(minZoom, zoom - zoomStep);

  }

  updateZoom();

}, { passive: false });


/* ZOOM BUTTONS */

document.getElementById("zoomIn")
  .addEventListener("click", () => {

    zoom = Math.min(maxZoom, zoom + zoomStep);
    updateZoom();

  });

document.getElementById("zoomOut")
  .addEventListener("click", () => {

    zoom = Math.max(minZoom, zoom - zoomStep);
    updateZoom();

  });

document.getElementById("zoomReset")
  .addEventListener("click", () => {

    zoom = 1;
    updateZoom();

  });


/* CLOSE CONTROLS */

lightboxClose.addEventListener("click", closeLightbox);

lightbox.addEventListener("click", event => {

  if (event.target === lightbox) {

    closeLightbox();

  }

});

document.addEventListener("keydown", event => {

  if (!lightbox.classList.contains("active")) return;

  switch (event.key) {

    case "Escape":
      closeLightbox();
      break;

    case "+":
    case "=":
      zoom = Math.min(maxZoom, zoom + zoomStep);
      updateZoom();
      break;

    case "-":
      zoom = Math.max(minZoom, zoom - zoomStep);
      updateZoom();
      break;

    case "0":
      zoom = 1;
      updateZoom();
      break;

  }

});


