/**
 * SAARTHI — API Client Module
 *
 * Centralized HTTP client with JWT authentication.
 * All API calls go through this module.
 */

const SaarthiAPI = (() => {
    const API_BASE = '/api';

    /**
     * Get the stored JWT token.
     */
    function getToken() {
        return localStorage.getItem('saarthi_token');
    }

    /**
     * Make an authenticated API request.
     * Automatically attaches the JWT Bearer token.
     */
    async function fetchWithAuth(url, options = {}) {
        const token = getToken();
        const headers = {
            'Content-Type': 'application/json',
            ...(options.headers || {}),
        };

        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }

        const response = await fetch(`${API_BASE}${url}`, {
            ...options,
            headers,
        });

        // If 401, redirect to login
        if (response.status === 401) {
            localStorage.removeItem('saarthi_token');
            localStorage.removeItem('saarthi_user');
            if (!window.location.pathname.includes('/login')) {
                window.location.href = '/login';
            }
        }

        return response;
    }

    /**
     * Login and store the JWT token.
     * Returns { success, data, error }
     */
    async function login(username, password) {
        try {
            const response = await fetch(`${API_BASE}/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password }),
            });

            const data = await response.json();

            if (response.ok) {
                localStorage.setItem('saarthi_token', data.access_token);
                localStorage.setItem('saarthi_user', JSON.stringify(data.user));
                return { success: true, data };
            } else {
                return { success: false, error: data.detail || 'Login failed' };
            }
        } catch (err) {
            return { success: false, error: 'Network error. Is the server running?' };
        }
    }

    /**
     * Register a new user and store the JWT token.
     * Returns { success, data, error }
     */
    async function register(username, password) {
        try {
            const response = await fetch(`${API_BASE}/auth/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password }),
            });

            const data = await response.json();

            if (response.ok) {
                localStorage.setItem('saarthi_token', data.access_token);
                localStorage.setItem('saarthi_user', JSON.stringify(data.user));
                return { success: true, data };
            } else {
                return { success: false, error: data.detail || 'Registration failed' };
            }
        } catch (err) {
            return { success: false, error: 'Network error. Is the server running?' };
        }
    }

    /**
     * Logout: clear token and notify the server.
     */
    async function logout() {
        try {
            await fetchWithAuth('/auth/logout', { method: 'POST' });
        } catch (e) {
            // Best-effort logout notification
        }
        localStorage.removeItem('saarthi_token');
        localStorage.removeItem('saarthi_user');
        window.location.href = '/login';
    }

    /**
     * Get the current user's info from the stored data.
     */
    function getCurrentUser() {
        const userStr = localStorage.getItem('saarthi_user');
        if (userStr) {
            try {
                return JSON.parse(userStr);
            } catch {
                return null;
            }
        }
        return null;
    }

    /**
     * Check if the user is authenticated.
     */
    function isAuthenticated() {
        return !!getToken();
    }

    // --- API Methods ---

    async function getHealth() {
        const res = await fetchWithAuth('/health');
        return res.json();
    }

    async function getTasks() {
        const res = await fetchWithAuth('/tasks');
        return res.json();
    }

    async function createTask(title, description, documentIds = []) {
        const res = await fetchWithAuth('/tasks', {
            method: 'POST',
            body: JSON.stringify({ 
                title, 
                description: description || null,
                document_ids: documentIds 
            }),
        });
        return { ok: res.ok, data: await res.json() };
    }

    async function getTask(taskId) {
        const res = await fetchWithAuth(`/tasks/${taskId}`);
        return res.json();
    }

    async function getMe() {
        const res = await fetchWithAuth('/auth/me');
        return res.json();
    }

    async function searchKnowledge(query, topK = 5) {
        const res = await fetchWithAuth(`/knowledge/search`, {
            method: 'POST',
            body: JSON.stringify({ query: query, top_k: topK })
        });
        return res.json();
    }

    // Public API
    return {
        login,
        register,
        logout,
        getCurrentUser,
        isAuthenticated,
        getToken,
        fetchWithAuth,
        getHealth,
        getTasks,
        createTask,
        getTask,
        getMe,
        searchKnowledge,
    };
})();
