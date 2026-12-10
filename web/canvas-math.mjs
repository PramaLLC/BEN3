export function fitScale(image, viewport, padding = 24) {
  return Math.min(
    Math.max(1, viewport.width - padding * 2) / image.width,
    Math.max(1, viewport.height - padding * 2) / image.height,
  );
}

// Keep the image point under the cursor stationary while changing scale.
export function scaleAt(camera, scale, anchor = { x: 0, y: 0 }) {
  const ratio = scale / camera.scale;
  return {
    scale,
    x: anchor.x - (anchor.x - camera.x) * ratio,
    y: anchor.y - (anchor.y - camera.y) * ratio,
  };
}

export function clampPan(camera, image, viewport, padding = 24) {
  const limitX = Math.max(0, (image.width * camera.scale - viewport.width + padding * 2) / 2);
  const limitY = Math.max(0, (image.height * camera.scale - viewport.height + padding * 2) / 2);
  return {
    ...camera,
    x: Math.max(-limitX, Math.min(limitX, camera.x)),
    y: Math.max(-limitY, Math.min(limitY, camera.y)),
  };
}
