import { fitScale, scaleAt, clampPan } from "./canvas-math.mjs";

export class CanvasViewport {
  constructor() {
    this.viewport = document.querySelector("#image-viewport");
    this.frame = document.querySelector("#image-frame");
    this.select = document.querySelector("#zoom-select");
    this.out = document.querySelector("#zoom-out");
    this.inside = document.querySelector("#zoom-in");
    this.fitButton = document.querySelector("#zoom-fit");
    this.actual = document.querySelector("#zoom-actual");
    this.slider = document.querySelector("#compare-slider");
    this.handle = document.querySelector("#compare-handle");
    this.image = null;
    this.camera = { scale: 1, x: 0, y: 0 };
    this.fitted = true;
    this.pointers = new Map();
    this.comparePointer = null;
    this.out.addEventListener("click", () => this.zoomBy(1 / 1.25));
    this.inside.addEventListener("click", () => this.zoomBy(1.25));
    this.fitButton.addEventListener("click", () => this.fit());
    this.actual.addEventListener("click", () => this.setScale(1));
    this.handle.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      const direction = event.key === "ArrowLeft" ? -1 : 1;
      this.slider.value = String(Number(this.slider.value) + direction * (event.shiftKey ? 10 : 1));
      this.frame.style.setProperty("--split", `${this.slider.value}%`);
    });
    this.select.addEventListener("change", () => {
      if (this.select.value === "fit") this.fit();
      else if (this.select.value !== "custom") this.setScale(Number(this.select.value));
    });
    this.viewport.addEventListener("wheel", (event) => {
      if (!this.image) return;
      event.preventDefault();
      let delta = event.deltaY;
      if (event.deltaMode === 1) delta *= 16;
      else if (event.deltaMode === 2) delta *= this.viewport.clientHeight;
      const factor = Math.exp(-Math.max(-500, Math.min(500, delta)) * (event.ctrlKey ? 0.008 : 0.002));
      this.zoomBy(factor, this.anchor(event.clientX, event.clientY));
    }, { passive: false });
    this.viewport.addEventListener("dblclick", (event) => {
      if (event.target.closest("#compare-handle")) return;
      event.preventDefault();
      this.fit();
    });
    this.viewport.addEventListener("keydown", (event) => {
      if (event.target === this.slider || !this.image) return;
      if (["+", "=", "-", "0", "1"].includes(event.key)) {
        event.preventDefault();
        if (event.key === "0") this.fit();
        else if (event.key === "1") this.setScale(1);
        else this.zoomBy(event.key === "-" ? 1 / 1.25 : 1.25);
      }
    });
    this.viewport.addEventListener("pointerdown", (event) => this.pointerDown(event));
    this.viewport.addEventListener("pointermove", (event) => this.pointerMove(event));
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      this.viewport.addEventListener(type, (event) => this.pointerEnd(event));
    }
    new ResizeObserver(() => this.resize()).observe(this.viewport);
  }

  get size() { return { width: this.viewport.clientWidth, height: this.viewport.clientHeight }; }
  get minimumScale() { return Math.min(0.05, fitScale(this.image, this.size)); }

  setImage(image) {
    if (this.image?.id === image?.id && this.image?.width === image?.width && this.image?.height === image?.height) return;
    this.image = image || null;
    for (const button of [this.select, this.out, this.inside, this.fitButton, this.actual]) button.disabled = !image;
    if (image) {
      this.frame.style.width = `${image.width}px`;
      this.frame.style.height = `${image.height}px`;
      this.fit();
    }
  }

  anchor(clientX, clientY) {
    const bounds = this.viewport.getBoundingClientRect();
    return { x: clientX - bounds.left - bounds.width / 2, y: clientY - bounds.top - bounds.height / 2 };
  }

  fit() {
    if (!this.image) return;
    this.fitted = true;
    this.camera = { scale: fitScale(this.image, this.size), x: 0, y: 0 };
    this.apply();
  }

  resize() {
    if (!this.image || !this.viewport.clientWidth || !this.viewport.clientHeight) return;
    if (this.fitted) this.fit();
    else this.apply();
  }

  zoomBy(factor, anchor) {
    if (this.image) this.setScale(this.camera.scale * factor, anchor);
  }

  setScale(scale, anchor) {
    if (!this.image) return;
    this.fitted = false;
    const target = Math.max(this.minimumScale, Math.min(8, scale));
    this.camera = scaleAt(this.camera, target, anchor);
    this.apply();
  }

  apply() {
    this.camera = clampPan(this.camera, this.image, this.size);
    const { scale, x, y } = this.camera;
    this.frame.style.transform = `translate(-50%, -50%) translate(${x}px, ${y}px) scale(${scale})`;
    this.frame.style.setProperty("--inverse-zoom", String(1 / scale));
    this.frame.style.setProperty("--divider-width", `${2 / scale}px`);
    this.viewport.classList.toggle("can-pan", !this.fitted);
    this.viewport.dataset.zoom = String(scale);
    const percent = `${Number((scale * 100).toFixed(scale < 0.1 ? 1 : 0))}%`;
    const fitPercent = Math.round(fitScale(this.image, this.size) * 100);
    this.select.options[0].textContent = `适应 (${fitPercent}%)`;
    const imageTop = this.size.height / 2 + y - this.image.height * scale / 2;
    const visibleTop = Math.max(0, imageTop);
    const visibleBottom = Math.min(this.size.height, imageTop + this.image.height * scale);
    this.handle.style.top = `${((visibleTop + visibleBottom) / 2 - imageTop) / scale}px`;
    if (this.fitted) this.select.value = "fit";
    else {
      const match = [...this.select.options].find((option) => Number(option.value) === scale);
      if (match) this.select.value = match.value;
      else {
        this.select.querySelector('[value="custom"]').textContent = percent;
        this.select.value = "custom";
      }
    }
    this.out.disabled = scale <= this.minimumScale + 0.00001;
    this.inside.disabled = scale >= 8;
  }

  pointerDown(event) {
    if (!this.image || (event.pointerType === "mouse" && event.button !== 0)) return;
    if (event.target.closest("#compare-handle")) {
      this.comparePointer = event.pointerId;
      this.viewport.setPointerCapture(event.pointerId);
      this.handle.focus({ preventScroll: true });
      event.preventDefault();
      return;
    }
    if (this.comparePointer !== null) return;
    event.preventDefault();
    this.viewport.focus({ preventScroll: true });
    this.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    this.viewport.setPointerCapture(event.pointerId);
    this.viewport.classList.add("panning");
  }

  pointerMove(event) {
    if (event.pointerId === this.comparePointer) {
      const bounds = this.frame.getBoundingClientRect();
      const split = Math.max(0, Math.min(100, (event.clientX - bounds.left) / bounds.width * 100));
      this.slider.value = String(Math.round(split));
      this.frame.style.setProperty("--split", `${split}%`);
      return;
    }
    const previous = this.pointers.get(event.pointerId);
    if (!previous) return;
    const before = [...this.pointers.values()];
    this.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    const after = [...this.pointers.values()];
    if (after.length === 2) {
      const distance = (points) => Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y);
      const middle = (points) => ({ x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2 });
      const oldMiddle = middle(before);
      const newMiddle = middle(after);
      if (distance(before) > 0) this.zoomBy(distance(after) / distance(before), this.anchor(oldMiddle.x, oldMiddle.y));
      this.camera.x += newMiddle.x - oldMiddle.x;
      this.camera.y += newMiddle.y - oldMiddle.y;
    } else {
      this.camera.x += event.clientX - previous.x;
      this.camera.y += event.clientY - previous.y;
    }
    this.apply();
  }

  pointerEnd(event) {
    if (this.comparePointer === event.pointerId) this.comparePointer = null;
    this.pointers.delete(event.pointerId);
    if (!this.pointers.size) this.viewport.classList.remove("panning");
  }
}
