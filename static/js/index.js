document.addEventListener("DOMContentLoaded", function () {
    const serverURL = "http://127.0.0.1:5000";

    // Check if user is already logged in
    const username = localStorage.getItem('username');

    // UI Element References
    const authSection = document.getElementById('authSection');
    const dashboardSection = document.getElementById('dashboardSection');
    const usernameDisplay = document.getElementById('usernameDisplay');
    const loginForm = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');
    const loginAlert = document.getElementById('loginAlert');
    const studentsAlert = document.getElementById('studentsAlert');
    const studentsTableBody = document.getElementById('studentsTableBody');
    const logoutBtn = document.getElementById('logoutBtn');
    const studentDetailsModal = new bootstrap.Modal(document.getElementById('studentDetailsModal'), {});
    const studentDetailsContent = document.getElementById('studentDetailsContent');
    const markAttendanceBtn = document.getElementById('markAttendanceBtn');

    // Current student reference for modal
    let currentStudent = null;

    // Function to check authentication status and update UI
    function checkAuthStatus() {
        if (username) {
            // User is authenticated
            authSection.style.display = 'none';
            dashboardSection.style.display = 'block';
            usernameDisplay.textContent = username;

            // Load students list
            loadStudentsList();
        } else {
            // User is not authenticated
            authSection.style.display = 'block';
            dashboardSection.style.display = 'none';
        }
    }

    // Function to load students list from the server
    async function loadStudentsList() {
        try {
            showStudentsAlert("Loading students list...", "info");

            const response = await fetch(`${serverURL}/get_students?username=${username}`);

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(`Server error: ${errorData.error || response.status}`);
            }

            const data = await response.json();

            if (!data.students || data.students.length === 0) {
                studentsTableBody.innerHTML = `
                    <tr>
                        <td colspan="5" class="text-center">No students found. Click "Register New Student" to add.</td>
                    </tr>
                `;
                hideStudentsAlert();
                return;
            }

            // Populate students table
            studentsTableBody.innerHTML = '';
            data.students.forEach(student => {
                const row = document.createElement('tr');
                row.innerHTML = `
                    <td>${student.rollNumber}</td>
                    <td>${student.name}</td>
                    <td>${student.class}</td>
                    <td>${student.gender}</td>
                    <td>
                        <button class="btn btn-sm btn-primary view-details" data-roll="${student.rollNumber}">
                            View Details
                        </button>
                    </td>
                `;
                studentsTableBody.appendChild(row);
            });

            // Add event listeners to view details buttons
            document.querySelectorAll('.view-details').forEach(button => {
                button.addEventListener('click', function () {
                    const rollNumber = this.getAttribute('data-roll');
                    viewStudentDetails(rollNumber);
                });
            });

            hideStudentsAlert();
        } catch (error) {
            console.error("Error loading students:", error);
            showStudentsAlert(`Failed to load students: ${error.message}`, "danger");
        }
    }

    // Function to view student details
    async function viewStudentDetails(rollNumber) {
        try {
            const response = await fetch(`${serverURL}/student_details?username=${username}&rollNumber=${rollNumber}`);

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(`Server error: ${errorData.error || response.status}`);
            }

            const data = await response.json();
            currentStudent = data.student;

            // Format attendance records
            let attendanceHtml = '';
            if (currentStudent.attendance && currentStudent.attendance.length > 0) {
                attendanceHtml = `
                    <div class="mt-4">
                        <h5>Attendance Records</h5>
                        <div class="table-responsive">
                            <table class="table table-sm table-bordered">
                                <thead>
                                    <tr>
                                        <th>Date</th>
                                        <th>Time</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${currentStudent.attendance.map(record => `
                                        <tr>
                                            <td>${record.date}</td>
                                            <td>${record.time}</td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                `;
            } else {
                attendanceHtml = `
                    <div class="mt-4">
                        <p class="text-muted">No attendance records found for this student.</p>
                    </div>
                `;
            }

            // Populate modal content
            studentDetailsContent.innerHTML = `
                <div class="row">
                    <div class="col-md-6">
                        <p><strong>Name:</strong> ${currentStudent.name}</p>
                        <p><strong>Roll Number:</strong> ${currentStudent.rollNumber}</p>
                        <p><strong>Class:</strong> ${currentStudent.class}</p>
                        <p><strong>Gender:</strong> ${currentStudent.gender}</p>
                        <p><strong>Category:</strong> ${currentStudent.category}</p>
                    </div>
                    <div class="col-md-6">
                        <p><strong>Date of Birth:</strong> ${currentStudent.date_of_birth}</p>
                        <p><strong>Father's Name:</strong> ${currentStudent.father_name}</p>
                        <p><strong>Mother's Name:</strong> ${currentStudent.mother_name}</p>
                        <p><strong>Academic Year:</strong> ${currentStudent.academicYear}</p>
                    </div>
                </div>
                ${attendanceHtml}
            `;

            // Show modal
            studentDetailsModal.show();
        } catch (error) {
            console.error("Error loading student details:", error);
            showStudentsAlert(`Failed to load student details: ${error.message}`, "danger");
        }
    }

    // Function to mark attendance
    async function markAttendance(rollNumber) {
        try {
            const response = await fetch(`${serverURL}/mark_attendance`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    username,
                    rollNumber
                }),
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(`Server error: ${errorData.error || response.status}`);
            }

            const result = await response.json();

            // Refresh the student details to show new attendance
            viewStudentDetails(rollNumber);

            showStudentsAlert(result.message, "success");
        } catch (error) {
            console.error("Error marking attendance:", error);
            showStudentsAlert(`Failed to mark attendance: ${error.message}`, "danger");
        }
    }

    // Function to show login alert
    function showLoginAlert(message, type = "info") {
        loginAlert.textContent = message;
        loginAlert.className = 'alert mt-3';

        if (type === 'success') {
            loginAlert.classList.add('alert-success');
        } else if (type === 'danger') {
            loginAlert.classList.add('alert-danger');
        } else if (type === 'info') {
            loginAlert.classList.add('alert-info');
        } else if (type === 'warning') {
            loginAlert.classList.add('alert-warning');
        }

        loginAlert.style.display = 'block';
    }

    // Function to show students alert
    function showStudentsAlert(message, type = "info") {
        studentsAlert.textContent = message;
        studentsAlert.className = 'alert mt-3 mb-3';

        if (type === 'success') {
            studentsAlert.classList.add('alert-success');
        } else if (type === 'danger') {
            studentsAlert.classList.add('alert-danger');
        } else if (type === 'info') {
            studentsAlert.classList.add('alert-info');
        } else if (type === 'warning') {
            studentsAlert.classList.add('alert-warning');
        }

        studentsAlert.style.display = 'block';
    }

    // Function to hide login alert
    function hideLoginAlert() {
        loginAlert.style.display = 'none';
    }

    // Function to hide students alert
    function hideStudentsAlert() {
        studentsAlert.style.display = 'none';
    }

    // Event listeners
    if (loginForm) {
        loginForm.addEventListener('submit', async function (event) {
            event.preventDefault();

            const username = document.getElementById('loginUsername').value;
            const password = document.getElementById('loginPassword').value;

            try {
                showLoginAlert("Logging in...", "info");

                const response = await fetch(`${serverURL}/api/login`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        username,
                        password
                    }),
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(`Login failed: ${errorData.error || response.status}`);
                }

                const result = await response.json();
                showLoginAlert(result.message, "success");

                // Store username in localStorage
                localStorage.setItem('username', username);

                // Update UI
                setTimeout(() => {
                    window.location.href = "/";
                }, 500);
            } catch (error) {
                console.error("Login error:", error);
                showLoginAlert(error.message, "danger");
            }
        });
    }

    if (registerForm) {
        registerForm.addEventListener('submit', async function (event) {
            event.preventDefault();

            const username = document.getElementById('registerUsername').value;
            const password = document.getElementById('registerPassword').value;
            const confirmPassword = document.getElementById('confirmPassword').value;

            if (password !== confirmPassword) {
                showLoginAlert("Passwords do not match", "danger");
                return;
            }

            try {
                showLoginAlert("Registering...", "info");

                const response = await fetch(`${serverURL}/api/register`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        username,
                        password
                    }),
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(`Registration failed: ${errorData.error || response.status}`);
                }

                const result = await response.json();
                showLoginAlert(result.message + ". You can now log in.", "success");

                // Clear form
                registerForm.reset();

                // Switch to login tab
                document.getElementById('login-tab').click();
            } catch (error) {
                console.error("Registration error:", error);
                showLoginAlert(error.message, "danger");
            }
        });
    }

    if (logoutBtn) {
        logoutBtn.addEventListener('click', function () {
            // Clear localStorage
            localStorage.removeItem('username');

            // Update UI
            checkAuthStatus();
        });
    }

    if (markAttendanceBtn) {
        markAttendanceBtn.addEventListener('click', function () {
            window.location.href = "/attendance";
        });
    }

    // Initialize the page
    checkAuthStatus();
});