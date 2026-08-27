/**
 * SAARTHI — Main Application Logic
 *
 * Manages the dashboard, tasks, audit views, and navigation.
 * Only loaded on index.html (the authenticated app shell).
 */

document.addEventListener('DOMContentLoaded', () => {
    // Bail if not authenticated (auth.js handles redirect)
    if (!SaarthiAPI.isAuthenticated()) return;

    // --- Initialize User Display ---
    const user = SaarthiAPI.getCurrentUser();
    if (user) {
        const nameEl = document.getElementById('user-display-name');
        const roleEl = document.getElementById('user-role-badge');
        if (nameEl) nameEl.textContent = user.username;
        if (roleEl) roleEl.textContent = user.role;
    }

    // --- Navigation ---
    const navItems = document.querySelectorAll('.nav-item[data-section]');
    const sections = document.querySelectorAll('.content-section');

    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            if (item.classList.contains('disabled')) return;

            const sectionId = item.dataset.section;

            // Update active nav
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');

            // Show section
            sections.forEach(s => s.classList.remove('active'));
            const target = document.getElementById(`section-${sectionId}`);
            if (target) target.classList.add('active');

            // Load section data
            if (sectionId === 'dashboard') loadDashboard();
            if (sectionId === 'tasks') loadTasks();
            if (sectionId === 'audit') loadAudit();
            if (sectionId === 'ai-test') loadModelStatus();
            if (sectionId === 'knowledge') loadKnowledgeBase();
        });
    });

    // --- Dashboard ---
    async function loadDashboard() {
        try {
            const health = await SaarthiAPI.getHealth();

            const statusEl = document.getElementById('system-status');
            const versionEl = document.getElementById('system-version');
            const dbEl = document.getElementById('db-status');
            const extEl = document.getElementById('external-api-status');
            const tbody = document.getElementById('components-tbody');

            if (statusEl) {
                statusEl.textContent = health.status === 'healthy' ? '● Healthy' : '● Degraded';
                statusEl.className = 'status-card-value ' + (health.status === 'healthy' ? 'healthy' : 'warning');
            }
            if (versionEl) versionEl.textContent = health.version;
            if (dbEl) {
                dbEl.textContent = health.database === 'connected' ? '● Connected' : '● Disconnected';
                dbEl.className = 'status-card-value ' + (health.database === 'connected' ? 'healthy' : 'error');
            }
            if (extEl) {
                extEl.textContent = health.external_api_enabled ? '⚠ Enabled' : '✓ Disabled';
                extEl.className = 'status-card-value ' + (health.external_api_enabled ? 'warning' : 'healthy');
            }

            // Components table
            if (tbody && health.components) {
                tbody.innerHTML = '';
                for (const [name, status] of Object.entries(health.components)) {
                    const row = document.createElement('tr');
                    const cssClass = status.replace('_', '-');
                    row.innerHTML = `
                        <td>${name.charAt(0).toUpperCase() + name.slice(1)}</td>
                        <td><span class="status-badge ${cssClass}">${status.replace('_', ' ')}</span></td>
                    `;
                    tbody.appendChild(row);
                }
            }
        } catch (err) {
            console.error('Failed to load dashboard:', err);
        }
    }

    // --- Tasks ---
    let currentPollingTaskId = null;
    let pollInterval = null;

    async function loadTasks() {
        stopPolling();
        
        document.getElementById('tasks-list').style.display = 'block';
        
        const detailView = document.getElementById('task-detail-view');
        if (detailView) detailView.style.display = 'none';
        
        const listEl = document.getElementById('tasks-list');
        if (!listEl) return;

        try {
            const data = await SaarthiAPI.getTasks();
            if (data.tasks && data.tasks.length > 0) {
                listEl.innerHTML = data.tasks.map(task => `
                    <div class="task-card" data-task-id="${task.id}" style="cursor: pointer;">
                        <div class="task-card-header">
                            <span class="task-card-title">${escapeHtml(task.title)}</span>
                            <span class="task-status ${task.status}">${task.status}</span>
                        </div>
                        <div class="task-card-meta">
                            Created: ${new Date(task.created_at).toLocaleString()}
                            ${task.description ? ` — ${escapeHtml(task.description)}` : ''}
                        </div>
                    </div>
                `).join('');
                
                // Attach click listeners to cards
                document.querySelectorAll('.task-card').forEach(card => {
                    card.addEventListener('click', () => {
                        viewTaskDetails(card.dataset.taskId);
                    });
                });
            } else {
                listEl.innerHTML = '<p class="empty-state">No tasks yet. Create your first task!</p>';
            }
        } catch (err) {
            listEl.innerHTML = '<p class="empty-state">Failed to load tasks.</p>';
            console.error('Failed to load tasks:', err);
        }
    }

    async function viewTaskDetails(taskId) {
        document.getElementById('tasks-list').style.display = 'none';
        
        const detailView = document.getElementById('task-detail-view');
        if (!detailView) return;
        detailView.style.display = 'block';
        
        const newTaskForm = document.getElementById('new-task-form');
        if (newTaskForm) newTaskForm.hidden = true;
        
        // Start polling
        currentPollingTaskId = taskId;
        pollTaskDetails(); // Immediate first fetch
        pollInterval = setInterval(pollTaskDetails, 2000);
    }
    
    function stopPolling() {
        currentPollingTaskId = null;
        if (pollInterval) {
            clearInterval(pollInterval);
            pollInterval = null;
        }
    }

    async function pollTaskDetails() {
        if (!currentPollingTaskId) return;
        
        try {
            const res = await fetch(`/api/tasks/${currentPollingTaskId}`, {
                headers: { 'Authorization': `Bearer ${localStorage.getItem('saarthi_token')}` }
            });
            if (res.ok) {
                const task = await res.json();
                renderTaskDetails(task);
                
                // Stop polling if completed or failed
                if (['COMPLETED', 'FAILED', 'CANCELLED'].includes(task.status)) {
                    stopPolling();
                }
            }
        } catch (err) {
            console.error("Failed to poll task", err);
        }
    }
    
    function renderTaskDetails(task) {
        document.getElementById('detail-task-title').textContent = task.title;
        document.getElementById('detail-task-desc').textContent = task.description || '';
        
        const statusSpan = document.getElementById('detail-task-status');
        statusSpan.textContent = task.status;
        statusSpan.className = 'badge';
        if (task.status === 'COMPLETED') statusSpan.classList.add('text-success');
        else if (task.status === 'FAILED') statusSpan.classList.add('text-danger');
        else if (task.status === 'CANCELLED') statusSpan.classList.add('text-gray');
        else statusSpan.classList.add('text-warning');
        
        const planDiv = document.getElementById('detail-task-plan');
        const resultDiv = document.getElementById('detail-task-result');
        
        if (task.plan) {
            try {
                let planData = typeof task.plan === 'string' ? JSON.parse(task.plan) : task.plan;
                let stepsHtml = '';
                
                if (planData && planData.steps) {
                    planData.steps.forEach(step => {
                        let icon = '○';
                        let color = 'inherit';
                        
                        if (step.status === 'success') { icon = '✓'; color = '#4caf50'; }
                        else if (step.status === 'running') { icon = '▶'; color = '#ff9800'; }
                        else if (step.status === 'failed') { icon = '❌'; color = '#f44336'; }
                        
                        stepsHtml += `<div style="margin-bottom: 8px; color: ${color};">
                            <strong>${icon} [${step.step_id}] ${escapeHtml(step.capability)}</strong>: ${escapeHtml(step.description)}
                        </div>`;
                        
                        if (step.error) {
                            stepsHtml += `<div style="margin-left: 20px; color: #f44336; font-size: 0.9em; margin-bottom: 8px;">Error: ${escapeHtml(step.error)}</div>`;
                        }
                    });
                } else {
                    stepsHtml = '<span class="text-gray">Plan structure unrecognized.</span>';
                }
                planDiv.innerHTML = stepsHtml;
            } catch (e) {
                planDiv.innerHTML = `<span class="text-gray">Failed to parse plan JSON: ${e.message}</span>`;
            }
        } else {
            planDiv.innerHTML = '<span class="text-gray">No plan generated yet.</span>';
        }
        
        if (task.result) {
            // Parse markdown-style links [filename](/path) into clickable download links
            let resultHtml = escapeHtml(task.result);
            resultHtml = resultHtml.replace(
                /\[([^\]]+)\]\(([^)]+)\)/g,
                '<a href="$2" download class="artifact-download-link" style="color: var(--primary-color); text-decoration: underline; font-weight: 500;">📥 $1</a>'
            );
            // Convert newlines to <br>
            resultHtml = resultHtml.replace(/\n/g, '<br>');
            resultDiv.innerHTML = resultHtml;
        } else {
            resultDiv.innerHTML = '<span class="text-gray">No result yet.</span>';
        }
        
        // Fetch and render artifacts
        const artifactsContainer = document.getElementById('task-artifacts-container');
        const artifactsList = document.getElementById('task-artifacts-list');
        
        SaarthiAPI.fetchWithAuth(`/tasks/${task.id}/workspace`)
            .then(res => res.json())
            .then(data => {
                if (data.files && data.files.length > 0) {
                    artifactsContainer.style.display = 'block';
                    let html = '';
                    data.files.forEach(file => {
                        const dlUrl = `/api/tasks/${task.id}/workspace/${file}`;
                        const icon = file.endsWith('.pdf') ? '📕' : file.endsWith('.docx') ? '📘' : '📄';
                        html += `
                            <div style="border: 1px solid var(--border-color); padding: 12px 16px; border-radius: 8px; display: flex; align-items: center; gap: 12px; background: var(--bg-color); margin-bottom: 6px;">
                                <span style="font-size: 1.4em;">${icon}</span>
                                <div style="flex: 1;">
                                    <div style="font-weight: 500;">${escapeHtml(file)}</div>
                                </div>
                                <a href="${dlUrl}" download="${escapeHtml(file)}" style="padding: 6px 14px; border-radius: 6px; background: var(--primary-color); color: white; text-decoration: none; font-size: 0.85em; font-weight: 500;">⬇ Download</a>
                            </div>
                        `;
                    });
                    artifactsList.innerHTML = html;
                } else {
                    artifactsContainer.style.display = 'none';
                    artifactsList.innerHTML = '';
                }
            })
            .catch(err => {
                console.error("Failed to fetch artifacts", err);
            });
    }

    // Attach listener after DOM loads to back button
    document.addEventListener('DOMContentLoaded', () => {
        const backBtn = document.getElementById('back-to-tasks-btn');
        if (backBtn) {
            backBtn.addEventListener('click', loadTasks);
        }
    });

    // New Task Form
    const newTaskBtn = document.getElementById('new-task-btn');
    const newTaskForm = document.getElementById('new-task-form');
    const cancelTaskBtn = document.getElementById('cancel-task-btn');
    const createTaskForm = document.getElementById('create-task-form');

    if (newTaskBtn && newTaskForm) {
        newTaskBtn.addEventListener('click', async () => {
            newTaskForm.hidden = !newTaskForm.hidden;
            if (!newTaskForm.hidden) {
                // Populate documents
                const docContainer = document.getElementById('task-context-docs');
                docContainer.innerHTML = '<span class="text-gray text-sm">Loading documents...</span>';
                try {
                    const res = await SaarthiAPI.fetchWithAuth('/knowledge/documents');
                    if (res.ok) {
                        const data = await res.json();
                        if (data.items.length === 0) {
                            docContainer.innerHTML = '<span class="text-gray text-sm">No documents available in Knowledge Base.</span>';
                        } else {
                            docContainer.innerHTML = data.items.map(doc => `
                                <label style="display: flex; align-items: center; gap: 8px; margin-bottom: 5px;">
                                    <input type="checkbox" name="task-docs" value="${escapeHtml(doc.id)}" data-filename="${escapeHtml(doc.filename)}">
                                    <span style="font-size: 0.9em;">${escapeHtml(doc.filename)}</span>
                                </label>
                            `).join('');
                        }
                    }
                } catch (e) {
                    docContainer.innerHTML = '<span class="text-danger text-sm">Failed to load documents.</span>';
                }
            }
        });
    }

    if (cancelTaskBtn && newTaskForm) {
        cancelTaskBtn.addEventListener('click', () => {
            newTaskForm.hidden = true;
        });
    }

    if (createTaskForm) {
        createTaskForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const title = document.getElementById('task-title').value.trim();
            let description = document.getElementById('task-description').value.trim();

            if (!title) return;

            // Collect selected document IDs
            const selectedDocs = Array.from(document.querySelectorAll('input[name="task-docs"]:checked'));
            const documentIds = selectedDocs.map(cb => cb.value);
            const documentNames = selectedDocs.map(cb => cb.dataset.filename);
            
            if (documentNames.length > 0) {
                const contextStr = "Context to use: " + documentNames.join(", ");
                description = description ? `${description}\n\n${contextStr}` : contextStr;
            }

            const result = await SaarthiAPI.createTask(title, description, documentIds);
            if (result.ok) {
                newTaskForm.hidden = true;
                createTaskForm.reset();
                loadTasks();
            } else {
                alert('Failed to create task: ' + (result.data?.detail || 'Unknown error'));
            }
        });
    }

    // --- Audit Log ---
    async function loadAudit() {
        const auditEl = document.getElementById('audit-log');
        if (!auditEl) return;

        // Only admins can really see this, but we'll try anyway
        try {
            const res = await SaarthiAPI.fetchWithAuth('/audit');
            if (res.ok) {
                const data = await res.json();
                if (data.items && data.items.length > 0) {
                    auditEl.innerHTML = data.items.map(entry => `
                        <div class="audit-entry ${entry.success ? 'success' : 'failure'}">
                            <span class="audit-time">${new Date(entry.timestamp).toLocaleString()}</span>
                            <span class="audit-action">${escapeHtml(entry.action)}</span>
                            <span class="audit-details">${escapeHtml(entry.resource_type)}${entry.details ? ': ' + escapeHtml(entry.details) : ''}</span>
                        </div>
                    `).join('');
                } else {
                    auditEl.innerHTML = '<p class="empty-state">No audit entries yet.</p>';
                }
            } else {
                auditEl.innerHTML = '<p class="empty-state">Audit log requires admin access.</p>';
            }
        } catch (err) {
            auditEl.innerHTML = '<p class="empty-state">Failed to load audit log.</p>';
        }
    }

    // --- Utility ---
    function escapeHtml(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    // --- AI Test View ---
    async function loadModelStatus() {
        const card = document.getElementById('model-status-card');
        if (!card) return;
        
        try {
            const res = await SaarthiAPI.fetchWithAuth('/models/status');
            if (res.ok) {
                const status = await res.json();
                const statusClass = status.is_ready ? 'text-success' : 'text-danger';
                const statusText = status.is_ready ? 'Ready' : 'Not Ready';
                
                card.innerHTML = `
                    <h3>Model Status</h3>
                    <div class="status-details mt-2">
                        <p><strong>Provider:</strong> ${status.provider}</p>
                        <p><strong>Model:</strong> ${status.name}</p>
                        <p><strong>Status:</strong> <span class="${statusClass}">${statusText}</span></p>
                        <p><strong>Latency:</strong> ${status.latency_ms ? status.latency_ms.toFixed(2) + ' ms' : 'N/A'}</p>
                        <p><strong>Mode:</strong> ${status.local_only ? 'Local Only' : 'External Allowed'}</p>
                        ${status.error ? `<p class="text-danger mt-1"><strong>Error:</strong> ${escapeHtml(status.error)}</p>` : ''}
                    </div>
                `;
            } else {
                throw new Error('Failed to fetch status');
            }
        } catch (error) {
            card.innerHTML = `
                <h3>Model Status</h3>
                <div class="status-details mt-2">
                    <p class="text-danger">Failed to load model status.</p>
                    <p class="text-sm text-gray">${escapeHtml(error.message)}</p>
                </div>
            `;
        }
    }

    const testForm = document.getElementById('ai-test-form');
    if (testForm) {
        testForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const promptInput = document.getElementById('test-prompt');
            const submitBtn = document.getElementById('test-submit-btn');
            const responseArea = document.getElementById('test-response-area');
            const responseContent = document.getElementById('test-response-content');
            const metricsContent = document.getElementById('test-metrics');
            
            const prompt = promptInput.value.trim();
            if (!prompt) return;
            
            // UI Loading state
            submitBtn.disabled = true;
            submitBtn.textContent = 'Generating...';
            responseArea.style.display = 'block';
            responseContent.innerHTML = '<span class="text-gray">Waiting for local model...</span>';
            metricsContent.innerHTML = '';
            
            try {
                const res = await SaarthiAPI.fetchWithAuth('/models/generate', {
                    method: 'POST',
                    body: JSON.stringify({ prompt: prompt, temperature: 0.7 })
                });
                
                const data = await res.json();
                if (res.ok) {
                    // Format response
                    responseContent.textContent = data.text;
                    
                    // Format metrics
                    metricsContent.innerHTML = `
                        <strong>Model:</strong> ${escapeHtml(data.model)} | 
                        <strong>Latency:</strong> ${data.latency_ms ? data.latency_ms.toFixed(2) : 'N/A'} ms | 
                        <strong>Tokens:</strong> ${data.usage.total_tokens || 'N/A'} 
                        (${data.usage.prompt_tokens || 0} prompt + ${data.usage.completion_tokens || 0} completion)
                    `;
                } else {
                    responseContent.innerHTML = `<span class="text-danger">Generation failed: ${escapeHtml(data.detail || 'Unknown error')}</span>`;
                }
            } catch (error) {
                responseContent.innerHTML = `<span class="text-danger">Request failed: ${escapeHtml(error.message)}</span>`;
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Generate';
                loadModelStatus();
            }
        });
    }

    // --- Knowledge Base ---
    let kbPollInterval = null;

    async function loadKnowledgeBase() {
        const tbody = document.querySelector('#kb-docs-table tbody');
        if (!tbody) return;
        
        try {
            const res = await SaarthiAPI.fetchWithAuth('/knowledge/documents');
            if (res.ok) {
                const data = await res.json();
                tbody.innerHTML = '';
                
                if (data.items.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="3" class="text-center text-gray">No documents uploaded.</td></tr>';
                    return;
                }
                
                data.items.forEach(doc => {
                    const tr = document.createElement('tr');
                    
                    const statusClass = doc.status === 'COMPLETED' ? 'text-success' : 
                                      (doc.status === 'FAILED' ? 'text-danger' : 'text-warning');
                                      
                    tr.innerHTML = `
                        <td>
                            <strong>${escapeHtml(doc.filename)}</strong>
                            <div class="text-sm text-gray">${doc.chunk_count} chunks</div>
                        </td>
                        <td class="${statusClass}">${escapeHtml(doc.status)}</td>
                        <td>
                            <button class="btn btn-sm btn-danger delete-doc-btn" data-id="${doc.id}">Delete</button>
                        </td>
                    `;
                    tbody.appendChild(tr);
                });
                
                // Check if we need to poll
                const needsPolling = data.items.some(doc => ['QUEUED', 'PROCESSING'].includes(doc.status));
                
                if (needsPolling && !kbPollInterval) {
                    kbPollInterval = setInterval(loadKnowledgeBase, 3000);
                } else if (!needsPolling && kbPollInterval) {
                    clearInterval(kbPollInterval);
                    kbPollInterval = null;
                }
                
                // Attach delete listeners
                document.querySelectorAll('.delete-doc-btn').forEach(btn => {
                    btn.addEventListener('click', async (e) => {
                        const id = e.target.dataset.id;
                        if (confirm('Delete this document from the knowledge base?')) {
                            await SaarthiAPI.fetchWithAuth(`/knowledge/documents/${id}`, { method: 'DELETE' });
                            loadKnowledgeBase();
                        }
                    });
                });
                
            }
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="3" class="text-danger">Failed to load documents: ${err.message}</td></tr>`;
        }
    }
    
    const kbUploadForm = document.getElementById('kb-upload-form');
    if (kbUploadForm) {
        kbUploadForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const fileInput = document.getElementById('kb-file-input');
            const file = fileInput.files[0];
            if (!file) return;
            
            const btn = document.getElementById('kb-upload-btn');
            btn.disabled = true;
            btn.textContent = 'Uploading...';
            
            const formData = new FormData();
            formData.append('file', file);
            
            try {
                const res = await fetch('/api/knowledge/documents', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${localStorage.getItem('saarthi_token')}`
                    },
                    body: formData
                });
                
                if (res.ok) {
                    fileInput.value = '';
                    loadKnowledgeBase(); // Starts polling automatically
                } else {
                    const err = await res.json();
                    alert(`Upload failed: ${err.detail}`);
                }
            } catch (err) {
                alert(`Upload failed: ${err.message}`);
            } finally {
                btn.disabled = false;
                btn.textContent = 'Upload';
            }
        });
    }

    // --- Search & RAG Tabs ---
    const tabKbAsk = document.getElementById('tab-kb-ask');
    const tabKbSearch = document.getElementById('tab-kb-search');
    const kbAskContainer = document.getElementById('kb-ask-container');
    const kbSearchContainer = document.getElementById('kb-search-container');

    if (tabKbAsk && tabKbSearch) {
        tabKbAsk.addEventListener('click', () => {
            tabKbAsk.classList.add('active');
            tabKbAsk.style.borderBottom = '2px solid var(--primary-color)';
            tabKbAsk.style.color = 'inherit';
            tabKbAsk.style.fontWeight = 'bold';
            
            tabKbSearch.classList.remove('active');
            tabKbSearch.style.borderBottom = 'none';
            tabKbSearch.style.color = 'var(--text-gray)';
            tabKbSearch.style.fontWeight = 'normal';
            
            kbAskContainer.style.display = 'block';
            kbSearchContainer.style.display = 'none';
        });

        tabKbSearch.addEventListener('click', () => {
            tabKbSearch.classList.add('active');
            tabKbSearch.style.borderBottom = '2px solid var(--primary-color)';
            tabKbSearch.style.color = 'inherit';
            tabKbSearch.style.fontWeight = 'bold';
            
            tabKbAsk.classList.remove('active');
            tabKbAsk.style.borderBottom = 'none';
            tabKbAsk.style.color = 'var(--text-gray)';
            tabKbAsk.style.fontWeight = 'normal';
            
            kbSearchContainer.style.display = 'block';
            kbAskContainer.style.display = 'none';
        });
    }

    // --- Raw Search Form ---
    const kbSearchForm = document.getElementById('kb-search-form');
    if (kbSearchForm) {
        kbSearchForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const queryInput = document.getElementById('kb-search-query');
            const query = queryInput.value.trim();
            if (!query) return;
            
            const btn = document.getElementById('kb-search-btn');
            const resultsArea = document.getElementById('kb-search-results-area');
            const resultsList = document.getElementById('kb-search-results-list');
            
            btn.disabled = true;
            btn.textContent = 'Searching...';
            resultsArea.style.display = 'block';
            resultsList.innerHTML = '<span class="text-gray">Searching vector store...</span>';
            
            try {
                const data = await SaarthiAPI.searchKnowledge(query, 5);
                
                if (data.results && data.results.length > 0) {
                    let html = '';
                    data.results.forEach(res => {
                        const meta = res.metadata;
                        const pageText = meta.page_number ? ` (Page ${meta.page_number})` : '';
                        html += `
                            <div style="border-left: 3px solid var(--primary-color); padding-left: 10px; margin-bottom: 10px;">
                                <div style="font-size: 0.8em; color: #888;">
                                    <strong>${escapeHtml(meta.filename)}</strong>${pageText} — Score: ${res.metadata.score.toFixed(2)}
                                </div>
                                <div style="font-size: 0.9em; margin-top: 5px;">
                                    "${escapeHtml(res.text)}"
                                </div>
                            </div>
                        `;
                    });
                    resultsList.innerHTML = html;
                } else {
                    resultsList.innerHTML = '<em>No relevant results found.</em>';
                }
            } catch (err) {
                resultsList.innerHTML = `<span class="text-danger">Search error: ${escapeHtml(err.message)}</span>`;
            } finally {
                btn.disabled = false;
                btn.textContent = 'Search';
            }
        });
    }

    // --- RAG Ask Form ---
    const kbAskForm = document.getElementById('kb-ask-form');
    if (kbAskForm) {
        kbAskForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const queryInput = document.getElementById('kb-query');
            const query = queryInput.value.trim();
            if (!query) return;
            
            const btn = document.getElementById('kb-ask-btn');
            const responseArea = document.getElementById('kb-response-area');
            const contentBox = document.getElementById('kb-response-content');
            const sourcesBox = document.getElementById('kb-sources');
            const metricsBox = document.getElementById('kb-metrics');
            
            btn.disabled = true;
            btn.textContent = 'Thinking...';
            responseArea.style.display = 'block';
            contentBox.innerHTML = '<span class="text-gray">Retrieving and generating...</span>';
            sourcesBox.innerHTML = '';
            metricsBox.innerHTML = '';
            
            try {
                const res = await SaarthiAPI.fetchWithAuth('/knowledge/ask', {
                    method: 'POST',
                    body: JSON.stringify({ query: query })
                });
                
                const data = await res.json();
                if (res.ok) {
                    contentBox.textContent = data.answer;
                    
                    // Store for download
                    window._lastRagQuery = query;
                    window._lastRagAnswer = data.answer;
                    window._lastRagSources = [];
                    
                    if (data.sources && data.sources.length > 0) {
                        let sourcesHtml = '<strong>Sources:</strong><ul style="padding-left: 20px; margin-top: 5px;">';
                        data.sources.forEach(src => {
                            const p = src.metadata.page_number ? `(Page ${src.metadata.page_number})` : '';
                            const label = `${src.metadata.filename} ${p} - Score: ${src.metadata.score.toFixed(2)}`;
                            sourcesHtml += `<li>${escapeHtml(label)}</li>`;
                            window._lastRagSources.push(label);
                        });
                        sourcesHtml += '</ul>';
                        sourcesBox.innerHTML = sourcesHtml;
                    } else {
                        sourcesBox.innerHTML = '<em>No relevant sources found.</em>';
                    }
                    
                    metricsBox.innerHTML = `Model: ${data.model} | Retrieval: ${data.retrieval_latency_ms.toFixed(0)}ms | Generation: ${data.generation_latency_ms.toFixed(0)}ms`;
                    
                    // Show download buttons
                    const downloadActions = document.getElementById('kb-download-actions');
                    if (downloadActions) downloadActions.style.display = 'flex';
                } else {
                    contentBox.innerHTML = `<span class="text-danger">Failed: ${escapeHtml(data.detail)}</span>`;
                }
            } catch (err) {
                contentBox.innerHTML = `<span class="text-danger">Error: ${escapeHtml(err.message)}</span>`;
            } finally {
                btn.disabled = false;
                btn.textContent = 'Ask';
            }
        });
    }

    // --- Initial Load ---
    loadDashboard();
});
