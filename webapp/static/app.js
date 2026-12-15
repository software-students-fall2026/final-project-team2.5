const fileInput = document.getElementById("file-input");
const startButton = document.getElementById("start-camera");
const captureButton = document.getElementById("capture");
const stopButton = document.getElementById("stop-camera");
const video = document.getElementById("camera");
const canvas = document.getElementById("snapshot");
const preview = document.getElementById("preview");
const convertButton = document.getElementById("convert");
const status = document.getElementById("status");
const result = document.getElementById("result");
const downloadLink = document.getElementById("download-result");
const fontSizeInput = document.getElementById("font-size");
const spacingInput = document.getElementById("spacing");

let currentBlob = null;
let stream = null;
let previewUrl = null;
let resultUrl = null;
let sourceRevision = 0;
let conversionPending = false;
let cameraRevision = 0;
let captureRevision = 0;

function setStatus(message) {
  status.textContent = message;
}

function updateConvertButton() {
  convertButton.disabled = !currentBlob || conversionPending;
}

function clearResult() {
  result.hidden = true;
  downloadLink.hidden = true;
  result.removeAttribute("src");
  downloadLink.removeAttribute("href");

  if (resultUrl) URL.revokeObjectURL(resultUrl);
  resultUrl = null;
}

function showPreview(blob) {
  sourceRevision += 1;
  currentBlob = blob;
  clearResult();

  if (previewUrl) URL.revokeObjectURL(previewUrl);

  previewUrl = URL.createObjectURL(blob);
  preview.src = previewUrl;
  preview.hidden = false;

  updateConvertButton();
}

function stopCamera() {
  cameraRevision += 1;

  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
  }

  stream = null;
  video.srcObject = null;
  video.hidden = true;
  startButton.disabled = false;
  captureButton.disabled = true;
  stopButton.disabled = true;
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  if (!file) return;

  showPreview(file);
  setStatus("Image ready. Choose settings and convert.");
});

startButton.addEventListener("click", async () => {
  if (startButton.disabled || stream) return;

  const revision = ++cameraRevision;

  startButton.disabled = true;
  stopButton.disabled = false;

  setStatus("Starting camera...");

  try {
    const newStream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false,
    });

    if (revision !== cameraRevision) {
      newStream.getTracks().forEach((track) => track.stop());
      return;
    }

    stream = newStream;
    video.srcObject = stream;
    video.hidden = false;
    captureButton.disabled = false;

    setStatus("Camera on. Capture a frame when you are ready.");
  } catch (error) {
    if (revision !== cameraRevision) return;

    stopCamera();

    setStatus(
      "Camera unavailable. Allow camera access or upload a file instead."
    );
  }
});

stopButton.addEventListener("click", () => {
  stopCamera();
  setStatus("Camera stopped.");
});

captureButton.addEventListener("click", () => {
  if (!stream || !video.videoWidth || !video.videoHeight) {
    setStatus("Camera is not ready yet.");
    return;
  }

  const camera = cameraRevision;
  const source = sourceRevision;
  const capture = ++captureRevision;

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;

  canvas.getContext("2d").drawImage(
    video,
    0,
    0,
    canvas.width,
    canvas.height
  );

  canvas.toBlob((blob) => {
    if (
      camera !== cameraRevision ||
      source !== sourceRevision ||
      capture !== captureRevision
    ) {
      return;
    }

    if (!blob) {
      setStatus("Could not capture a frame.");
      return;
    }

    showPreview(blob);
    setStatus("Frame captured. Choose settings and convert.");
  }, "image/png");
});

convertButton.addEventListener("click", async () => {
  if (conversionPending) return;

  if (!currentBlob) {
    setStatus("Choose or capture an image first.");
    return;
  }

  const revision = sourceRevision;
  const body = new FormData();

  body.append("file", currentBlob, currentBlob.name || "upload.png");
  body.append("font_size", fontSizeInput.value);
  body.append("spacing", spacingInput.value);

  conversionPending = true;

  updateConvertButton();
  clearResult();
  setStatus("Converting...");

  try {
    const response = await fetch("/convert", {
      method: "POST",
      body,
    });

    if (revision !== sourceRevision) return;

    if (!response.ok) {
      let message = "Conversion failed.";

      try {
        const payload = await response.json();
        if (payload.error) message = payload.error;
      } catch (error) {
        // Keep the fallback message for non-JSON responses.
      }

      if (revision === sourceRevision) setStatus(message);
      return;
    }

    const imageBlob = await response.blob();

    if (revision !== sourceRevision) return;

    resultUrl = URL.createObjectURL(imageBlob);
    result.src = resultUrl;
    result.hidden = false;

    downloadLink.href = resultUrl;
    downloadLink.download =
      imageBlob.type === "image/png" ? "ascii.png" : "ascii.jpg";

    downloadLink.hidden = false;

    setStatus("Done.");
  } catch (error) {
    if (revision === sourceRevision) {
      setStatus("Could not reach the server.");
    }
  } finally {
    conversionPending = false;
    updateConvertButton();
  }
});

window.addEventListener("pagehide", (event) => {
  stopCamera();

  if (event.persisted) return;

  sourceRevision += 1;
  clearResult();

  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
});