"use strict";

import { CanvasViewport } from "./canvas.js";
import { initCustomSelects } from "./custom-select.js";
import { MediaPreview } from "./media.js";

const $ = (selector) => document.querySelector(selector);
const ui = {
  input: $("#file-input"), zone: $("#dropzone"), empty: $("#empty-state"),
  preview: $("#preview-area"), frame: $("#image-frame"), original: $("#original-image"),
  result: $("#result-image"), loading: $("#image-loading"), slider: $("#compare-slider"),
  line: $("#compare-line"), download: $("#download-button"), list: $("#image-list"),
};
let jobs = [];
let selectedId = null;
let view = "result";
let background = "checker-dark";
let backgroundName = "暗色棋盘";
let pollTimer;
let toastTimer;
let thumbnailSignature = "";
let isUploading = false;
let exporting = false;
initCustomSelects();
const canvas = new CanvasViewport();
const media = new MediaPreview(toast);

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { element.hidden = true; }, 5000);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("工作台连接中断，请确认启动窗口仍然打开，然后刷新页面。");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "请求失败，请稍后重试。");
  return data;
}

function selectedJob() { return jobs.find((job) => job.id === selectedId); }
function transparentBackground() { return background === "transparent" || background === "checker-dark"; }
function videoJob(job) { return job?.kind === "video"; }
function sizeLabel(bytes) {
  if (!bytes) return "";
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

function renderThumbnails() {
  const signature = jobs.map((j) => `${j.id}:${j.status}`).join("|");
  if (signature !== thumbnailSignature) {
    thumbnailSignature = signature;
    ui.list.replaceChildren();
    for (const job of jobs) {
      const button = document.createElement("button");
      button.className = "thumbnail";
      button.dataset.id = job.id;
      button.setAttribute("aria-label", `查看 ${job.name}`);
      const picture = document.createElement("span");
      picture.className = "thumbnail-picture";
      const image = document.createElement("img");
      image.src = job.poster_url || job.original_url;
      image.alt = "";
      image.loading = "lazy";
      const status = document.createElement("span");
      status.className = `thumb-status ${job.status === "error" ? "failed" : job.status === "complete" ? "" : "pending"}`;
      status.textContent = job.status === "complete" ? "✓" : job.status === "error" ? "!" : job.status === "cancelled" ? "停" : "···";
      status.title = job.message;
      picture.append(image);
      const copy = document.createElement("span");
      copy.className = "thumb-copy";
      const name = document.createElement("span");
      name.className = "thumb-name";
      name.textContent = job.name;
      const meta = document.createElement("span");
      meta.className = "thumb-meta";
      meta.textContent = `${videoJob(job) ? "视频 / " : ""}${job.width} × ${job.height}${job.size ? ` / ${sizeLabel(job.size)}` : ""}`;
      copy.append(name, meta);
      button.append(picture, copy, status);
      button.title = job.name;
      button.addEventListener("click", () => {
        selectedId = job.id;
        view = "result";
        render();
      });
      ui.list.append(button);
    }
  }
  for (const button of ui.list.children) {
    const selected = button.dataset.id === selectedId;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  }
}

function render() {
  const job = selectedJob();
  const complete = job?.status === "complete";
  const busy = job && ["queued", "processing"].includes(job.status);
  const failed = job && ["error", "cancelled"].includes(job.status);
  const video = videoJob(job);
  const format = video ? (transparentBackground() ? "WebM" : "MP4") : "PNG";
  ui.empty.hidden = !!job;
  ui.preview.hidden = !job;
  canvas.setImage(job);
  ui.download.disabled = !complete || exporting;
  $("#download-label").textContent = exporting ? "正在导出…" : `${video && !transparentBackground() ? "导出" : "下载"} ${format}`;
  $("#export-summary").textContent = `${format} / 原尺寸`;
  $("#export-format").textContent = video && transparentBackground() ? "WebM / 透明" : format;
  $("#video-audio-row").hidden = !video;
  $("#export-audio").textContent = job?.has_audio ? "保留音频" : "原片无音频";
  $("#export-hint").textContent = video ? "透明背景导出 WebM，纯色背景导出 MP4。音频与原视频同步保留。" : "保持原图尺寸，导出当前选择的背景。";
  $("#dimensions").textContent = job ? `${job.width} × ${job.height}` : "";
  $("#file-name").textContent = job?.name || "未选择素材";
  $("#file-name").title = job?.name || "";
  $("#file-detail").textContent = job ? `${job.width} × ${job.height}${video ? ` / ${job.duration.toFixed(1)} 秒 / ${job.fps.toFixed(2)} fps` : " px"}${job.size ? ` / ${sizeLabel(job.size)}` : ""}` : "添加后自动开始处理";
  $("#image-count").textContent = String(jobs.length);
  $("#asset-empty").hidden = !!jobs.length;
  $("#export-dimensions").textContent = job ? `${job.width} × ${job.height}` : "—";
  $("#export-background").textContent = transparentBackground() ? "透明" : backgroundName;
  $("#export-mode").textContent = transparentBackground() ? "透明背景" : `${backgroundName}背景`;
  $("#background-name").textContent = backgroundName;
  document.querySelectorAll("[data-background]").forEach((button) => {
    const selected = button.dataset.background === background;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  $("#job-error").hidden = !failed;
  $("#job-error").textContent = failed ? job.message : "";
  $("#retry-button").hidden = !failed;
  if (!exporting) $("#download-note").textContent = complete ? video ? (transparentBackground() ? "VP9 + Alpha / 保留音频" : "H.264 / 保留音频") : "原尺寸 / 保留清晰细节" : busy ? "处理完成后可下载" : failed ? "重新处理后即可下载" : "请选择素材";
  $("#job-progress").hidden = !video || !busy;
  $("#processing-progress").value = job?.progress || 0;
  $("#progress-label").textContent = video && busy ? `${Math.round(job.progress || 0)}% / ${job.message}` : "";
  $("#cancel-button").disabled = !!job?.cancel_requested;
  $("#cancel-button").textContent = job?.cancel_requested ? "正在停止…" : "停止处理";

  document.querySelectorAll("[data-view]").forEach((button) => {
    const mode = button.dataset.view;
    if (mode === "original") button.textContent = video ? "原片" : "原图";
    button.disabled = mode === "compare" ? !complete : mode === "original" ? !job : false;
    button.setAttribute("aria-pressed", String(mode === view));
  });

  if (job) {
    const originalView = view === "original" || !complete;
    const compare = view === "compare" && complete;
    const poster = video ? job.poster_url : job.original_url;
    if (ui.original.getAttribute("src") !== poster) ui.original.src = poster;
    if (!video && complete && ui.result.getAttribute("src") !== job.result_url) ui.result.src = job.result_url;
    ui.result.hidden = video || !complete || originalView;
    ui.original.hidden = video ? !!job.preview_ready : !originalView && !compare;
    ui.frame.classList.toggle("original-view", originalView);
    ui.frame.classList.toggle("checker", background === "transparent" && !originalView);
    ui.frame.classList.toggle("checker-dark", background === "checker-dark" && !originalView);
    ui.frame.style.backgroundColor = transparentBackground() ? (background === "checker-dark" ? "#2b2b30" : "#d5d5d5") : `#${background}`;
    ui.frame.style.setProperty("--image-ratio", `${job.width} / ${job.height}`);
    ui.line.hidden = !compare;
    ui.slider.hidden = !compare;
    ui.loading.hidden = !busy;
    $("#processing-label").textContent = job.message;
    $("#preview-label").textContent = busy ? "素材正在本机处理中" : failed ? "处理未完成" : originalView ? (video ? "原片" : "原图") : compare ? `左侧${video ? "原片" : "原图"} / 右侧结果` : background === "checker-dark" ? "暗色棋盘 / 透明" : `${backgroundName}背景`;
    $("#processing-time").textContent = complete ? `处理用时 ${job.seconds} 秒` : "";
    $("#editor-status").textContent = busy ? job.message : complete ? "已完成 / 可继续添加素材" : job.message;
  }
  media.render(job, view);
  renderThumbnails();
}

function addJob(job) {
  jobs = [job, ...jobs.filter((item) => item.id !== job.id)].slice(0, 60);
  selectedId = job.id;
  view = "result";
  render();
  schedulePoll(500);
}

async function refresh() {
  try {
    const data = await api("/api/jobs");
    jobs = data.jobs;
    if (!selectedId || !jobs.some((job) => job.id === selectedId)) selectedId = jobs[0]?.id || null;
    render();
    if (jobs.some((job) => ["queued", "processing"].includes(job.status))) schedulePoll();
  } catch (error) {
    $("#editor-status").textContent = "连接中断，请保持启动窗口打开";
    toast(error.message);
  }
}

function schedulePoll(delay = 800) {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(refresh, delay);
}

async function uploadFiles(files) {
  if (isUploading) { toast("正在添加素材，请稍候。"); return; }
  const list = Array.from(files);
  if (!list.length) return;
  isUploading = true;
  let firstId;
  try {
    for (const file of list) {
      const video = /\.(mp4|mov|m4v|webm|mkv|avi)$/i.test(file.name);
      const limit = video ? 1024 * 1024 * 1024 : 30 * 1024 * 1024;
      if (file.size > limit) { toast(`${file.name} 超过 ${video ? "1 GB" : "30 MB"}，请缩小后重试。`); continue; }
      if (!video && !/\.(png|jpe?g|webp|bmp|tiff?)$/i.test(file.name) && !["image/png", "image/jpeg", "image/webp", "image/bmp", "image/tiff"].includes(file.type)) {
        toast("请添加图片或 MP4、MOV、WebM、MKV、AVI 视频。");
        continue;
      }
      const form = new FormData();
      form.append("file", file);
      try {
        $("#editor-status").textContent = `正在上传到本地：${file.name}`;
        const job = await api("/api/jobs", { method: "POST", body: form });
        firstId ||= job.id;
        addJob(job);
      } catch (error) { toast(error.message); }
    }
    if (firstId) { selectedId = firstId; render(); }
  } finally {
    isUploading = false;
    ui.input.value = "";
  }
}

document.querySelectorAll(".upload-trigger").forEach((button) => button.addEventListener("click", () => ui.input.click()));
ui.input.addEventListener("change", () => uploadFiles(ui.input.files));

let dragDepth = 0;
document.addEventListener("dragenter", (event) => {
  if (!Array.from(event.dataTransfer.types).includes("Files")) return;
  event.preventDefault();
  dragDepth++;
  $("#drag-overlay").hidden = false;
});
document.addEventListener("dragover", (event) => { if (Array.from(event.dataTransfer.types).includes("Files")) event.preventDefault(); });
document.addEventListener("dragleave", () => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) $("#drag-overlay").hidden = true;
});
document.addEventListener("drop", (event) => {
  event.preventDefault();
  dragDepth = 0;
  $("#drag-overlay").hidden = true;
  uploadFiles(event.dataTransfer.files);
});
window.addEventListener("blur", () => { dragDepth = 0; $("#drag-overlay").hidden = true; });
document.addEventListener("paste", (event) => {
  const images = Array.from(event.clipboardData?.files || []).filter((file) => file.type.startsWith("image/"));
  if (images.length) { event.preventDefault(); uploadFiles(images); }
});

$("#example-button").addEventListener("click", async () => {
  const button = $("#example-button");
  button.disabled = true;
  try { addJob(await api("/api/example", { method: "POST" })); }
  catch (error) { toast(error.message); }
  finally { button.disabled = false; }
});

document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => {
  view = button.dataset.view;
  render();
}));
ui.slider.addEventListener("input", () => { ui.frame.style.setProperty("--split", `${ui.slider.value}%`); });

function setBackground(value, name) {
  background = value;
  backgroundName = name;
  $("#background-name").textContent = name;
  document.querySelectorAll("[data-background]").forEach((button) => {
    const selected = button.dataset.background === value;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  render();
}
document.querySelectorAll("[data-background]").forEach((button) => button.addEventListener("click", () => setBackground(button.dataset.background, button.dataset.name)));
$("#custom-color").addEventListener("input", (event) => {
  const color = event.target.value;
  $("#color-value").textContent = color.toUpperCase();
  setBackground(color.slice(1), "自定义");
});

function downloadFile(url, name) {
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
}

async function waitForExport(url) {
  for (;;) {
    const result = await api(url);
    $("#export-progress").value = result.progress || 0;
    $("#download-note").textContent = `${result.message} ${result.progress || 0}%`;
    if (result.status === "complete") return;
    if (result.status === "error") throw new Error(result.message);
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

ui.download.addEventListener("click", async () => {
  const job = selectedJob();
  if (job?.status !== "complete") return;
  const stem = job.name.replace(/\.[^.]+$/, "");
  if (videoJob(job) && !transparentBackground()) {
    exporting = true;
    $("#export-progress").hidden = false;
    $("#export-progress").value = 0;
    render();
    try {
      const result = await api(`/api/jobs/${job.id}/export`, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({background}) });
      await waitForExport(result.url);
      downloadFile(`${result.url}?download=1`, `${stem}_foreground.mp4`);
      toast("MP4 已开始下载。");
    } catch (error) { toast(error.message); }
    finally { exporting = false; $("#export-progress").hidden = true; render(); }
  } else {
    downloadFile(`/api/jobs/${job.id}/download?background=${transparentBackground() ? "transparent" : background}`, `${stem}_foreground.${videoJob(job) ? "webm" : "png"}`);
    toast("已开始下载，请在浏览器的下载列表中查看。");
  }
});
$("#cancel-button").addEventListener("click", async () => {
  const job = selectedJob();
  if (!job) return;
  try {
    const result = await api(`/api/jobs/${job.id}/cancel`, {method:"POST"});
    jobs = jobs.map((item) => item.id === result.id ? result : item);
    render();
    schedulePoll();
  } catch (error) { toast(error.message); }
});
$("#retry-button").addEventListener("click", async () => {
  const job = selectedJob();
  if (!job) return;
  try { addJob(await api(`/api/jobs/${job.id}/retry`, { method: "POST" })); }
  catch (error) { toast(error.message); }
});

const help = $("#help-dialog");
$("#help-button").addEventListener("click", () => help.showModal());
$("#close-help").addEventListener("click", () => help.close());
help.addEventListener("click", (event) => { if (event.target === help) help.close(); });
$("#expand-button").addEventListener("click", () => {
  const expanded = $("#workspace").classList.toggle("expanded");
  $("#expand-button").setAttribute("aria-label", expanded ? "收起预览" : "展开预览");
  $("#expand-button").title = expanded ? "收起预览" : "展开预览";
  canvas.resize();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    $("#workspace").classList.remove("expanded");
    $("#expand-button").setAttribute("aria-label", "展开预览");
    $("#expand-button").title = "展开预览";
    canvas.resize();
  }
});
refresh();
