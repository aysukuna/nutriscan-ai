/* ── Live Camera Module ── */
let cameraStream = null;
let cameraActive = false;
let captureInterval = null;

function getCameraContainer() { return document.getElementById('cameraContainer'); }
function getCameraVideo() { return document.getElementById('cameraVideo'); }
function getCameraCanvas() { return document.getElementById('cameraCanvas'); }

async function startCamera() {
  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } } });
    const video = getCameraVideo();
    video.srcObject = cameraStream;
    await video.play();
    cameraActive = true;
    document.getElementById('startCameraBtn').style.display = 'none';
    document.getElementById('stopCameraBtn').style.display = 'inline-flex';
    document.getElementById('captureBtn').style.display = 'inline-flex';
    document.getElementById('cameraFeed').style.display = 'block';
    document.getElementById('uploadZone').style.display = 'none';
    toast('Camera started 📷', 'info');
  } catch (e) {
    toast('Camera access denied: ' + e.message, 'error');
  }
}

function stopCamera() {
  if (cameraStream) { cameraStream.getTracks().forEach(t => t.stop()); cameraStream = null; }
  cameraActive = false;
  const video = getCameraVideo();
  if (video) video.srcObject = null;
  document.getElementById('startCameraBtn').style.display = 'inline-flex';
  document.getElementById('stopCameraBtn').style.display = 'none';
  document.getElementById('captureBtn').style.display = 'none';
  document.getElementById('cameraFeed').style.display = 'none';
  document.getElementById('uploadZone').style.display = 'block';
}

function captureAndAnalyze() {
  const video = getCameraVideo();
  const canvas = getCameraCanvas();
  if (!video || !cameraActive) return;
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  canvas.toBlob(async blob => {
    if (!blob) return;
    stopCamera();
    selectedFile = new File([blob], 'capture.jpg', { type: 'image/jpeg' });
    const url = URL.createObjectURL(blob);
    document.getElementById('previewImg').src = url;
    document.getElementById('scanPreview').style.display = 'block';
    toast('Photo captured! Click Analyze ✅', 'success');
  }, 'image/jpeg', 0.92);
}
