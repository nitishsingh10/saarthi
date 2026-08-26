/**
 * SAARTHI — Auth Module
 *
 * Handles login form submission and auth state checks.
 * Loaded on both login.html and index.html.
 */

document.addEventListener('DOMContentLoaded', () => {
    const loginForm = document.getElementById('login-form');
    const loginError = document.getElementById('login-error');
    const registerForm = document.getElementById('register-form');
    const registerError = document.getElementById('register-error');
    const tabLogin = document.getElementById('tab-login');
    const tabRegister = document.getElementById('tab-register');

    // --- Tab Switching ---
    if (tabLogin && tabRegister) {
        tabLogin.addEventListener('click', () => {
            tabLogin.classList.add('active');
            tabLogin.style.borderBottom = '2px solid var(--primary-color)';
            tabLogin.style.color = 'inherit';
            tabLogin.style.fontWeight = 'bold';
            
            tabRegister.classList.remove('active');
            tabRegister.style.borderBottom = 'none';
            tabRegister.style.color = 'var(--text-gray)';
            tabRegister.style.fontWeight = 'normal';
            
            loginForm.style.display = 'block';
            registerForm.style.display = 'none';
            if (loginError) loginError.hidden = true;
        });

        tabRegister.addEventListener('click', () => {
            tabRegister.classList.add('active');
            tabRegister.style.borderBottom = '2px solid var(--primary-color)';
            tabRegister.style.color = 'inherit';
            tabRegister.style.fontWeight = 'bold';
            
            tabLogin.classList.remove('active');
            tabLogin.style.borderBottom = 'none';
            tabLogin.style.color = 'var(--text-gray)';
            tabLogin.style.fontWeight = 'normal';
            
            registerForm.style.display = 'block';
            loginForm.style.display = 'none';
            if (registerError) registerError.hidden = true;
        });
    }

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

    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const username = document.getElementById('reg-username').value.trim();
            const password = document.getElementById('reg-password').value;
            const registerBtn = document.getElementById('register-btn');

            registerBtn.disabled = true;
            registerBtn.textContent = 'Creating Account...';
            if (registerError) registerError.hidden = true;

            const result = await SaarthiAPI.register(username, password);

            if (result.success) {
                window.location.href = '/';
            } else {
                if (registerError) {
                    registerError.textContent = result.error;
                    registerError.hidden = false;
                }
                registerBtn.disabled = false;
                registerBtn.textContent = 'Create Account';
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
