const serverURL = "http://127.0.0.1:5000";

// Get DOM elements
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const captureBtn = document.getElementById('capture-btn');
const markAttendanceBtn = document.getElementById('mark-attendance-btn');
const messageDiv = document.getElementById('message');

let capturedImage = null;

// Start video stream
async function startVideo() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true });
        video.srcObject = stream;
    } catch (err) {
        messageDiv.textContent = 'Error accessing camera: ' + err.message;
    }
}

// Capture photo from video stream
captureBtn.addEventListener('click', () => {
    const context = canvas.getContext('2d');
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    capturedImage = canvas.toDataURL('image/jpeg');
    markAttendanceBtn.disabled = false;
    messageDiv.textContent = 'Photo captured! Click "Mark Attendance" to proceed.';
});

// Mark attendance using the captured photo
markAttendanceBtn.addEventListener('click', async () => {
    if (!capturedImage) {
        messageDiv.textContent = 'No photo captured!';
        return;
    }

    // Disable buttons during API call
    captureBtn.disabled = true;
    markAttendanceBtn.disabled = true;
    messageDiv.textContent = 'Processing...';

    try {
        const response = await fetch('http://127.0.0.1:5000/mark_attendance', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                username: localStorage.getItem("username"),
                image: capturedImage,
            }),
        });

        const data = await response.json();

        // ❗ Handle error responses properly
        if (!response.ok) {
            messageDiv.textContent = data.error || data.message;
            return;
        }

        // ✅ Handle success cases
        if (data.student) {
            messageDiv.textContent = `Attendance marked for ${data.student} ✅`;
        } else {
            messageDiv.textContent = data.message;
        }
    } catch (err) {
        messageDiv.textContent = 'Error: ' + err.message;
    } finally {
        // Re-enable buttons
        captureBtn.disabled = false;
        markAttendanceBtn.disabled = true;
    }
});

// Start video stream when the page loads
startVideo();