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

function setStatus(message) {
  status.textContent = message;
}

function showPreview(blob) {
  currentBlob = blob;
  convertButton.disabled = false;
  if (previewUrl) {
    URL.revokeObjectURL(previewUrl);
  }
  previewUrl = URL.createObjectURL(blob);
  preview.src = previewUrl;
  preview.hidden = false;
  result.hidden = true;
  downloadLink.hidden = true;
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  if (!file) {
    return;
  }
  showPreview(file);
  setStatus("Image ready. Choose settings and convert.");
});

startButton.addEventListener("click", async () => {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    video.srcObject = stream;
    video.hidden = false;
    captureButton.disabled = false;
    stopButton.disabled = false;
    setStatus("Camera on. Capture a frame when you are ready.");
  } catch (error) {
    setStatus("Camera unavailable. Allow camera access or upload a file instead.");
  }
});

stopButton.addEventListener("click", () => {
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
  }
  video.hidden = true;
  captureButton.disabled = true;
  stopButton.disabled = true;
  setStatus("Camera stopped.");
});

captureButton.addEventListener("click", () => {
  const width = video.videoWidth || 640;
  const height = video.videoHeight || 480;
  canvas.width = width;
  canvas.height = height;
  canvas.getContext("2d").drawImage(video, 0, 0, width, height);
  canvas.toBlob((blob) => {
    if (!blob) {
      setStatus("Could not capture a frame.");
      return;
    }
    showPreview(blob);
    setStatus("Frame captured. Choose settings and convert.");
  }, "image/png");
});

convertButton.addEventListener("click", async () => {
  if (!currentBlob) {
    setStatus("Choose or capture an image first.");
    return;
  }
  const body = new FormData();
  const filename = currentBlob.name || "upload.png";
  body.append("file", currentBlob, filename);
  body.append("font_size", fontSizeInput.value);
  body.append("spacing", spacingInput.value);
  convertButton.disabled = true;
  result.hidden = true;
  downloadLink.hidden = true;
  setStatus("Converting...");
  try {
    const response = await fetch("/convert", { method: "POST", body });
    if (!response.ok) {
      let message = "Conversion failed.";
      try {
        const payload = await response.json();
        if (payload.error) {
          message = payload.error;
        }
      } catch (parseError) {
        message = "Conversion failed.";
      }
      setStatus(message);
      return;
    }
    const imageBlob = await response.blob();

    if (resultUrl) {
      URL.revokeObjectURL(resultUrl);
    }

    resultUrl = URL.createObjectURL(imageBlob);
    result.src = resultUrl;
    result.hidden = false;

    downloadLink.href = resultUrl;
    downloadLink.download =
      imageBlob.type === "image/png"
        ? "ascii.png"
        : "ascii.jpg";

    downloadLink.hidden = false;

    setStatus("Done.");
  } catch (error) {
    setStatus("Could not reach the server.");
  } finally {
    convertButton.disabled = currentBlob === null;
  }
});