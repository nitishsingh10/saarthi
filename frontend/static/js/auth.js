/**
 * SAARTHI — Auth Module
 *
 * Handles login form submission and auth state checks.
 * Loaded on both login.html and index.html.
 */

document.addEventListener('DOMContentLoaded', () => {
    const loginForm = document.getElementById('login-form');
    const loginError = document.getElementById('login-error');

    // --- Login Page Logic ---
    if (loginForm) {
        // If already authenticated, redirect to app
        if (SaarthiAPI.isAuthenticated()) {
            window.location.href = '/';
            return;
        }

        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const username = document.getElementById('username').value.trim();
            const password = document.getElementById('password').value;
            const loginBtn = document.getElementById('login-btn');

            // Disable button during request
            loginBtn.disabled = true;
            loginBtn.textContent = 'Signing in...';
            if (loginError) loginError.hidden = true;

            const result = await SaarthiAPI.login(username, password);

            if (result.success) {
                window.location.href = '/';
            } else {
                if (loginError) {
                    loginError.textContent = result.error;
                    loginError.hidden = false;
                }
                loginBtn.disabled = false;
                loginBtn.textContent = 'Sign In';
            }
        });
    }

    // --- App Page Auth Guard ---
    if (document.body.classList.contains('app-page')) {
        if (!SaarthiAPI.isAuthenticated()) {
            window.location.href = '/login';
            return;
        }
    }

    // --- Logout Button ---
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', () => {
            SaarthiAPI.logout();
        });
    }
});
