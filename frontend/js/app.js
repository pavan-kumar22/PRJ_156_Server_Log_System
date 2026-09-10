// ============================================================
// AICTE DEMO PORTAL - MAIN APPLICATION
// ============================================================

document.addEventListener("DOMContentLoaded", () => {

    console.log("AICTE frontend initialized.");

    // --------------------------------------------------------
    // PAGE INFORMATION
    // --------------------------------------------------------

    const currentPage =
        window.location.pathname.split("/").pop() || "index.html";

    const loggedIn =
        sessionStorage.getItem("aicte_demo_authenticated_v2") === "true";


    // --------------------------------------------------------
    // NAVIGATION VISIBILITY
    // --------------------------------------------------------

    document
        .querySelectorAll("[data-public-nav]")
        .forEach(item => {
            item.classList.toggle("d-none", loggedIn);
        });

    document
        .querySelectorAll("[data-auth-nav]")
        .forEach(item => {
            item.classList.toggle("d-none", !loggedIn);
        });


    // --------------------------------------------------------
    // COMMON ELEMENTS
    // --------------------------------------------------------

    const form = document.getElementById("action-form");

    const DEMO_ACCOUNTS = {

        Student: {
            username: "student001",
            password: "Student@123"
        },

        Faculty: {
            username: "teacher001",
            password: "Teacher@123"
        },

        Admin: {
            username: "developer001",
            password: "Developer@123"
        }
    };


    // ========================================================
    // SHOW RESULT
    // ========================================================

    function showResult(action, data = {}) {

        const result =
            document.getElementById("action-result");

        const resultAction =
            document.getElementById("result-action");

        const resultDetail =
            document.getElementById("result-detail");


        if (!result) {
            return;
        }


        if (resultAction) {
            resultAction.textContent = action;
        }


        if (resultDetail) {

            if (data.message) {

                resultDetail.textContent = data.message;

            } else if (Object.keys(data).length > 0) {

                resultDetail.textContent =
                    `Action sent successfully with ${Object.keys(data).length} field(s).`;

            } else {

                resultDetail.textContent =
                    "Action sent successfully.";
            }
        }


        result.classList.remove("d-none");

        result.scrollIntoView({
            behavior: "smooth",
            block: "nearest"
        });
    }


    // ========================================================
    // RUN BACKEND ACTION
    // ========================================================

    async function runAction(action, data = {}) {

        if (!action) {

            console.error("No action supplied.");

            return;
        }


        console.log("Running action:", action);
        console.log("Action data:", data);


        try {

            const result =
                await sendAction(action, data);


            console.log(
                "Backend action completed:",
                result
            );


            // ------------------------------------------------
            // SUCCESSFUL LOGIN
            // ------------------------------------------------

            if (action === "login_success") {

                sessionStorage.setItem(
                    "aicte_demo_authenticated_v2",
                    "true"
                );

                sessionStorage.setItem(
                    "aicte_demo_role",
                    data.role || "Student"
                );


                // Redirect only after backend succeeds

                window.location.href = "index.html";

                return;
            }


            // ------------------------------------------------
            // LOGOUT
            // ------------------------------------------------

            if (action === "logout") {

                sessionStorage.removeItem(
                    "aicte_demo_authenticated_v2"
                );

                sessionStorage.removeItem(
                    "aicte_demo_role"
                );

                window.location.href = "login.html";

                return;
            }


            // ------------------------------------------------
            // REGISTER
            // ------------------------------------------------

            if (
                action === "register" &&
                currentPage === "login.html"
            ) {

                window.location.href = "register.html";

                return;
            }


            // ------------------------------------------------
            // NORMAL RESULT
            // ------------------------------------------------

            showResult(action, data);


        } catch (error) {

            console.error(
                "Action failed:",
                action,
                error
            );


            showResult(
                action,
                {
                    message:
                        `Action failed: ${error.message}`
                }
            );
        }
    }


    // ========================================================
    // LOGIN PAGE
    // ========================================================

    if (currentPage === "login.html" && form) {

        console.log("Initializing login page.");


        // ----------------------------------------------------
        // CREATE PORTAL SELECTION PANEL
        // ----------------------------------------------------

        const rolePanel =
            document.createElement("div");

        rolePanel.className =
            "demo-panel rounded p-3 mb-4";


        rolePanel.innerHTML = `

            <div class="fw-semibold mb-2">
                Choose login portal
            </div>

            <div class="d-flex flex-wrap gap-2">

                <button
                    id="btn-student-login"
                    data-role="Student"
                    type="button"
                    class="btn btn-sm btn-outline-primary">
                    Student Login
                </button>

                <button
                    id="btn-faculty-login"
                    data-role="Faculty"
                    type="button"
                    class="btn btn-sm btn-outline-primary">
                    Teacher Login
                </button>

                <button
                    id="btn-admin-login"
                    data-role="Admin"
                    type="button"
                    class="btn btn-sm btn-outline-primary">
                    Developer Login
                </button>

            </div>

            <div
                id="login-credentials-hint"
                class="small text-secondary mt-3">
                Select a portal to see its demo credentials.
            </div>
        `;


        form.before(rolePanel);


        // ----------------------------------------------------
        // PORTAL BUTTONS
        // ----------------------------------------------------

        document
            .querySelectorAll("[data-role]")
            .forEach(button => {

                button.addEventListener("click", () => {

                    const role =
                        button.dataset.role;

                    const account =
                        DEMO_ACCOUNTS[role];


                    // Select role

                    const roleSelect =
                        form.querySelector(
                            'select[name="role"]'
                        );

                    if (roleSelect) {

                        roleSelect.value = role;
                    }


                    // Fill username

                    const usernameInput =
                        form.querySelector(
                            'input[name="username"]'
                        );

                    if (usernameInput && account) {

                        usernameInput.value =
                            account.username;
                    }


                    // Fill password

                    const passwordInput =
                        form.querySelector(
                            'input[name="password"]'
                        );

                    if (passwordInput && account) {

                        passwordInput.value =
                            account.password;
                    }


                    // Show credentials

                    const hint =
                        document.getElementById(
                            "login-credentials-hint"
                        );

                    if (hint && account) {

                        hint.textContent =
                            `Demo credentials — Username: ${account.username} · Password: ${account.password}`;
                    }


                    // Active button

                    document
                        .querySelectorAll("[data-role]")
                        .forEach(item => {

                            item.classList.remove(
                                "active"
                            );
                        });


                    button.classList.add("active");


                    if (usernameInput) {

                        usernameInput.focus();
                    }

                });

            });
    }


    // ========================================================
    // FORM SUBMISSION
    // ========================================================

    if (form) {

        form.addEventListener("submit", async event => {

            event.preventDefault();


            console.log(
                "Form submitted on:",
                currentPage
            );


            const action =
                form.dataset.action ||
                form.querySelector(
                    "[data-action]"
                )?.dataset.action;


            const formData =
                new FormData(form);


            const data =
                Object.fromEntries(
                    formData.entries()
                );


            console.log(
                "Form action:",
                action
            );

            console.log(
                "Form data:",
                data
            );


            // ------------------------------------------------
            // LOGIN VALIDATION
            // ------------------------------------------------

            if (currentPage === "login.html") {

                if (
                    !data.username?.trim() ||
                    !data.password ||
                    !data.role
                ) {

                    showResult(
                        "login_failure",
                        {
                            message:
                                "Please enter username, password and select a role."
                        }
                    );

                    return;
                }


                // --------------------------------------------
                // CHECK DEMO ACCOUNT
                // --------------------------------------------

                if (action === "login_success") {

                    const account =
                        DEMO_ACCOUNTS[data.role];


                    if (!account) {

                        showResult(
                            "login_failure",
                            {
                                message:
                                    "Invalid role selected."
                            }
                        );

                        return;
                    }


                    if (
                        data.username.trim() !==
                            account.username ||
                        data.password !==
                            account.password
                    ) {

                        console.warn(
                            "Invalid demo credentials."
                        );


                        // Send failed login event to backend

                        try {

                            await runAction(
                                "login_failure",
                                {
                                    username:
                                        data.username,
                                    role:
                                        data.role,
                                    reason:
                                        "Invalid demo credentials"
                                }
                            );

                        } catch (error) {

                            console.error(error);
                        }

                        return;
                    }
                }
            }


            // ------------------------------------------------
            // SEND ACTION
            // ------------------------------------------------

            if (action) {

                await runAction(
                    action,
                    data
                );
            }

        });
    }


    // ========================================================
    // NORMAL ACTION BUTTONS
    // ========================================================

    document
        .querySelectorAll(".action-btn")
        .forEach(button => {

            // Do not attach a click handler to submit buttons.
            // The form submit handler handles them.

            if (
                button.type === "submit"
            ) {
                return;
            }


            // Prevent duplicate binding

            if (
                button.dataset.bound === "true"
            ) {
                return;
            }


            button.dataset.bound = "true";


            button.addEventListener(
                "click",
                async event => {

                    event.preventDefault();


                    const action =
                        button.dataset.action;


                    if (!action) {

                        console.error(
                            "Button has no data-action:",
                            button
                        );

                        return;
                    }


                    console.log(
                        "Action button clicked:",
                        action
                    );


                    await runAction(
                        action,
                        {
                            source:
                                button.id ||
                                "action-button"
                        }
                    );
                }
            );
        });


    // ========================================================
    // QUICK DEMO BUTTONS
    // ========================================================

    document
        .querySelectorAll(
            "[data-prefill-action]"
        )
        .forEach(button => {

            if (
                button.dataset.boundQuick === "true"
            ) {
                return;
            }


            button.dataset.boundQuick = "true";


            button.addEventListener(
                "click",
                async event => {

                    event.preventDefault();


                    const action =
                        button.dataset.prefillAction;


                    console.log(
                        "Quick demo:",
                        action
                    );


                    await runAction(
                        action,
                        {
                            scenario:
                                button.textContent.trim()
                        }
                    );
                }
            );
        });


    // ========================================================
    // ROLE-BASED HOME PAGE
    // ========================================================

    if (
        loggedIn &&
        currentPage === "index.html"
    ) {

        const role =
            sessionStorage.getItem(
                "aicte_demo_role"
            ) || "Student";


        console.log(
            "Logged-in role:",
            role
        );


        document
            .querySelectorAll(
                "main > section.container"
            )
            .forEach(section => {

                section.classList.add(
                    "d-none"
                );
            });


        const views = {

            Student: {

                title:
                    "Student Portal",

                intro:
                    "Your student services",

                cards: `

                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Apply for Course
                                </h2>

                                <p class="small text-secondary">
                                    Start a course application.
                                </p>

                                <button
                                    data-action="apply_course"
                                    class="btn btn-primary action-btn">
                                    Apply
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Upload Document
                                </h2>

                                <p class="small text-secondary">
                                    Submit a supporting document.
                                </p>

                                <a
                                    data-action="document_upload"
                                    href="upload.html"
                                    class="btn btn-outline-primary action-btn">
                                    Upload
                                </a>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Certificate
                                </h2>

                                <p class="small text-secondary">
                                    Download your certificate.
                                </p>

                                <button
                                    data-action="download_certificate"
                                    class="btn btn-outline-primary action-btn">
                                    Download
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Pay Fees
                                </h2>

                                <p class="small text-secondary">
                                    Open simulated payment.
                                </p>

                                <a
                                    data-action="pay_fees"
                                    href="payment.html"
                                    class="btn btn-outline-primary action-btn">
                                    Pay Now
                                </a>

                            </div>

                        </div>

                    </div>
                `
            },


            Faculty: {

                title:
                    "Faculty Portal",

                intro:
                    "Your faculty services",

                cards: `

                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Verify Student
                                </h2>

                                <p class="small text-secondary">
                                    Review student verification.
                                </p>

                                <button
                                    data-action="verify_student"
                                    class="btn btn-primary action-btn">
                                    Verify
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Approve Request
                                </h2>

                                <p class="small text-secondary">
                                    Approve a pending request.
                                </p>

                                <button
                                    data-action="request_approved"
                                    class="btn btn-outline-success action-btn">
                                    Approve
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Reject Request
                                </h2>

                                <p class="small text-secondary">
                                    Reject a pending request.
                                </p>

                                <button
                                    data-action="request_rejected"
                                    class="btn btn-outline-danger action-btn">
                                    Reject
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-3">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Upload Result
                                </h2>

                                <p class="small text-secondary">
                                    Submit an examination result.
                                </p>

                                <button
                                    data-action="upload_result"
                                    class="btn btn-outline-primary action-btn">
                                    Upload
                                </button>

                            </div>

                        </div>

                    </div>
                `
            },


            Admin: {

                title:
                    "Admin Portal",

                intro:
                    "Your administration services",

                cards: `

                    <div class="col-md-6 col-lg-4">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    View Reports
                                </h2>

                                <p class="small text-secondary">
                                    Review portal activity reports.
                                </p>

                                <button
                                    data-action="view_reports"
                                    class="btn btn-primary action-btn">
                                    View Reports
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-4">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Restart Service
                                </h2>

                                <p class="small text-secondary">
                                    Trigger a service restart.
                                </p>

                                <button
                                    data-action="restart_service"
                                    class="btn btn-outline-primary action-btn">
                                    Restart
                                </button>

                            </div>

                        </div>

                    </div>


                    <div class="col-md-6 col-lg-4">

                        <div class="card service-card">

                            <div class="card-body p-4">

                                <h2 class="h5">
                                    Generate Audit
                                </h2>

                                <p class="small text-secondary">
                                    Request an audit report.
                                </p>

                                <button
                                    data-action="generate_audit"
                                    class="btn btn-outline-primary action-btn">
                                    Generate Audit
                                </button>

                            </div>

                        </div>

                    </div>
                `
            }
        };


        const view =
            views[role] ||
            views.Student;


        const statusStrip =
            document.querySelector(
                ".status-strip"
            );


        if (statusStrip) {

            statusStrip.insertAdjacentHTML(
                "beforebegin",

                `

                <section
                    class="container py-5 role-view">

                    <div class="section-label">
                        ${view.title}
                    </div>

                    <h1 class="h2 mb-1">
                        Welcome back
                    </h1>

                    <p class="text-secondary mb-4">
                        ${view.intro}.
                        Only ${role.toLowerCase()}
                        features are shown.
                    </p>

                    <div class="row g-4">

                        ${view.cards}

                    </div>

                    <div
                        id="action-result"
                        class="card result-card mt-4 d-none">

                        <div class="card-body">

                            <div class="result-icon">
                                Action Result
                            </div>

                            <div
                                class="mt-2 fw-semibold"
                                id="result-action">
                            </div>

                            <div
                                class="small text-secondary"
                                id="result-detail">
                            </div>

                        </div>

                    </div>

                </section>

                `
            );
        }


        // Bind dynamically-created buttons

        document
            .querySelectorAll(
                ".role-view .action-btn"
            )
            .forEach(button => {

                button.addEventListener(
                    "click",
                    async event => {

                        event.preventDefault();


                        await runAction(
                            button.dataset.action,
                            {
                                source:
                                    button.id ||
                                    "role-action"
                            }
                        );
                    }
                );
            });
    }

});