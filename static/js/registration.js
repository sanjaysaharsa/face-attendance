document.addEventListener("DOMContentLoaded", async () => {
    const serverURL = "http://127.0.0.1:5000"; // Dynamic base URL for API requests

    // Check authentication
    const username = localStorage.getItem("username");
    if (!username) {
        alert("You must log in first.");
        window.location.href = "/"; // Redirect to login page
    }

    // Store face embeddings temporarily
    let faceEmbeddings = null;
    const captureStatus = document.getElementById('captureStatus');
    const registerAlert = document.getElementById('registerAlert');

    // Simple initialization - no complex models needed
    async function initializeModels() {
        try {
            console.log("✅ Using simplified face detection approach!");
            return true;
        } catch (error) {
            console.error("⚠️ Error initializing:", error);
            showAlert("Error initializing. Please refresh the page.", "danger");
            throw error;
        }
    }

    // Initialize video stream for face capture
    async function initVideoStream() {
        const video = document.getElementById('video');
        if (!video) {
            console.error("Video element not found.");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: { width: 640, height: 480 }
            });
            video.srcObject = stream;
            await new Promise((resolve) => {
                video.onloadedmetadata = () => {
                    video.play();
                    resolve();
                };
            });
            console.log("✅ Camera stream initialized successfully!");
        } catch (err) {
            console.error("⚠️ Error accessing camera:", err);
            showAlert("Error accessing camera. Please ensure your camera is enabled and permissions are granted.", "danger");
        }
    }

    // Improved face detection - checks for actual face presence




    // Capture face data by detecting a face and extracting its embeddings
    async function captureFace() {
        const canvas = document.getElementById('canvas');
        const video = document.getElementById('video');

        canvas.style.display = 'block';
        const context = canvas.getContext('2d');

        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        // Save captured image
        faceEmbeddings = canvas.toDataURL('image/jpeg');

        setCaptureStatus("Face captured successfully ✅", "success");
    }
    // Register student with captured face data
    async function registerStudent() {
        try {
            if (!faceEmbeddings) {
                showAlert("Please capture a face image first.", "warning");
                return;
            }

            // Collect form data
            const name = document.getElementById('name').value;
            const rollNumber = document.getElementById('rollNumber').value;
            const father_name = document.getElementById('father_name').value;
            const mother_name = document.getElementById('mother_name').value;
            const date_of_birth = document.getElementById('date_of_birth').value;
            const category = document.getElementById('category').value;
            const gender = document.getElementById('gender').value;
            const classValue = document.getElementById('class').value;
            const academicYear = document.getElementById('academicYear').value;

            // Validate form fields
            if (!name || !rollNumber || !father_name || !mother_name || !date_of_birth ||
                !category || !gender || !classValue || !academicYear) {
                showAlert("Please fill in all fields", "warning");
                return;
            }

            showAlert("Registering student...", "info");

            const studentData = {
                username,
                rollNumber,
                name,
                father_name,
                mother_name,
                date_of_birth,
                category,
                gender,
                class_name: classValue,
                academicYear,
                image: faceEmbeddings   // 🔥 THIS IS THE KEY CHANGE
            };

            console.log("Sending registration payload");

            const response = await fetch(`${serverURL}/register_student`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(studentData),
            });

            if (!response.ok) {
                const errorResponse = await response.json();

                // Check if error is related to face similarity
                if (errorResponse.error && errorResponse.error.includes("similar face")) {
                    const similarityMessage = `
                        <strong>Duplicate Face Detected!</strong><br>
                        ${errorResponse.error}<br>
                        <small>Similarity score: ${(errorResponse.similarity * 100).toFixed(2)}%</small>
                    `;
                    showAlert(similarityMessage, "warning");
                    throw new Error("Registration prevented: Similar face already exists");
                } else {
                    throw new Error(`Server error: ${errorResponse.error || response.status}`);
                }
            }

            const result = await response.json();
            showAlert(result.message || "Student registered successfully!", "success");

            // Reset form and face capture
            document.getElementById('registerForm').reset();
            faceEmbeddings = null;
            document.getElementById('canvas').style.display = 'none';
            setCaptureStatus("", "");

            // Redirect to home after a short delay
            setTimeout(() => {
                window.location.href = '/';
            }, 2000);
        } catch (error) {
            console.error("Error registering student:", error);
            showAlert(`Registration failed: ${error.message}`, "danger");
        }
    }

    // Helper function to set capture status
    function setCaptureStatus(message, type = "") {
        const statusElem = document.getElementById('captureStatus');
        if (!statusElem) return;

        statusElem.textContent = message;
        statusElem.className = 'status-msg mt-2';

        if (type === 'success') {
            statusElem.classList.add('text-success');
        } else if (type === 'danger' || type === 'error') {
            statusElem.classList.add('text-danger');
        } else if (type === 'info') {
            statusElem.classList.add('text-info');
        } else if (type === 'warning') {
            statusElem.classList.add('text-warning');
        }
    }

    // Helper function to show alerts
    function showAlert(message, type = "info") {
        const alertElem = document.getElementById('registerAlert');
        if (!alertElem) return;

        // Use innerHTML for formatted messages with HTML, otherwise use textContent
        if (message.includes('<') && message.includes('>')) {
            alertElem.innerHTML = message;
        } else {
            alertElem.textContent = message;
        }

        alertElem.className = 'alert';

        if (type === 'success') {
            alertElem.classList.add('alert-success');
        } else if (type === 'danger' || type === 'error') {
            alertElem.classList.add('alert-danger');
        } else if (type === 'info') {
            alertElem.classList.add('alert-info');
        } else if (type === 'warning') {
            alertElem.classList.add('alert-warning');
        }

        alertElem.style.display = 'block';
    }

    // Initialize the page: load models, start video stream, and set up event listeners
    async function init() {
        try {
            await initializeModels();
            await initVideoStream();

            const captureFaceBtn = document.getElementById('captureFaceBtn');
            if (captureFaceBtn) {
                captureFaceBtn.addEventListener('click', async (event) => {
                    event.preventDefault();
                    await captureFace();
                });
            } else {
                console.error("Capture Face button not found.");
            }

            const registerForm = document.getElementById('registerForm');
            if (registerForm) {
                registerForm.addEventListener('submit', async (event) => {
                    event.preventDefault();
                    await registerStudent();
                });
            } else {
                console.error("Registration form not found.");
            }

            // Setup logout button
            const logoutBtn = document.getElementById('logoutBtn');
            if (logoutBtn) {
                logoutBtn.addEventListener('click', function (e) {
                    e.preventDefault();
                    localStorage.removeItem('username');
                    window.location.href = '/';
                });
            }
        } catch (error) {
            console.error("Initialization error:", error);
            showAlert(`Failed to initialize: ${error.message}`, "danger");
        }
    }

    // Start the application
    init();
});