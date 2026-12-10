export class MediaPreview {
  constructor(notify) {
    this.notify = notify;
    this.source = document.querySelector("#original-video");
    this.result = document.querySelector("#result-video");
    this.bar = document.querySelector("#video-player");
    this.toggle = document.querySelector("#video-toggle");
    this.seek = document.querySelector("#video-seek");
    this.clock = document.querySelector("#video-time");
    this.duration = document.querySelector("#video-duration");
    this.sound = document.querySelector("#video-sound");
    this.id = null;
    this.toggle.addEventListener("click", () => this.source.paused ? this.play() : this.pause());
    this.seek.addEventListener("input", () => {
      const time = Number(this.seek.value);
      this.source.currentTime = time;
      if (this.result.readyState) this.result.currentTime = time;
      this.updateClock();
    });
    this.sound.addEventListener("click", () => {
      this.source.muted = !this.source.muted;
      this.sound.textContent = this.source.muted ? "声音关" : "声音开";
      this.sound.setAttribute("aria-pressed", String(!this.source.muted));
    });
    this.source.addEventListener("timeupdate", () => {
      if (this.result.readyState && Math.abs(this.result.currentTime - this.source.currentTime) > .1) {
        this.result.currentTime = this.source.currentTime;
      }
      this.updateClock();
    });
    this.source.addEventListener("seeked", () => {
      if (this.result.readyState && Math.abs(this.result.currentTime - this.source.currentTime) > .03) this.result.currentTime = this.source.currentTime;
    });
    this.source.addEventListener("loadedmetadata", () => this.updateClock());
    this.result.addEventListener("loadedmetadata", () => {
      this.result.currentTime = this.source.currentTime;
      if (!this.source.paused) this.result.play().catch(() => {});
    });
    this.source.addEventListener("play", () => { this.toggle.textContent = "暂停"; });
    this.source.addEventListener("pause", () => {
      this.result.pause();
      if (this.result.readyState) this.result.currentTime = this.source.currentTime;
      this.toggle.textContent = "播放";
    });
    this.result.addEventListener("error", () => {
      if (this.result.getAttribute("src")) this.notify("当前浏览器无法播放透明 WebM，可下载后使用支持透明视频的软件查看。");
    });
  }

  format(time) {
    const value = Number.isFinite(time) ? Math.max(0, time) : 0;
    return `${String(Math.floor(value / 60)).padStart(2, "0")}:${(value % 60).toFixed(1).padStart(4, "0")}`;
  }

  updateClock() {
    this.clock.textContent = this.format(this.source.currentTime);
    if (Number.isFinite(this.source.duration)) {
      this.seek.max = String(this.source.duration);
      this.duration.textContent = this.format(this.source.duration);
    }
    this.seek.value = String(this.source.currentTime || 0);
    const length = Number(this.seek.max);
    this.seek.style.setProperty("--range-progress", `${length > 0 ? Number(this.seek.value) / length * 100 : 0}%`);
  }

  async play() {
    try {
      await this.source.play();
      if (this.result.readyState) {
        this.result.currentTime = this.source.currentTime;
        await this.result.play();
      }
    } catch {
      this.notify("视频暂时无法播放，请等待预览加载完成后重试。");
      this.pause();
    }
  }

  pause() { this.source.pause(); this.result.pause(); }

  render(job, view) {
    const video = job?.kind === "video";
    if (this.id !== job?.id) {
      this.pause();
      this.source.removeAttribute("src");
      this.result.removeAttribute("src");
      this.source.load();
      this.result.load();
      this.id = job?.id;
    }
    this.bar.hidden = !video;
    const ready = video && job.preview_ready;
    const complete = video && job.status === "complete";
    this.source.hidden = !ready || (complete && view === "result");
    this.result.hidden = !complete || view === "original";
    this.toggle.disabled = !ready;
    this.seek.disabled = !ready;
    this.sound.disabled = !ready || !job.has_audio;
    if (!video) return;
    this.duration.textContent = this.format(job.duration);
    if (ready && this.source.getAttribute("src") !== job.original_url) this.source.src = job.original_url;
    if (complete && this.result.getAttribute("src") !== job.result_url) this.result.src = job.result_url;
  }
}
