/**
 * PC Backend AI Admin Dashboard
 * Real-time monitoring and management interface
 */

// State
let currentPage = 1;
let pageSize = 20;
let statusFilter = '';
let refreshInterval = null;
let wsConnection = null;

// DOM Elements
const connectionStatus = document.getElementById('connectionStatus');
const serverInfo = document.getElementById('serverInfo');
const jobsList = document.getElementById('jobsList');
const devicesList = document.getElementById('devicesList');
const jobStats = document.getElementById('jobStats');

// Pairing elements
const pairingForm = document.getElementById('pairingForm');
const pairingCodeInput = document.getElementById('pairingCode');
const pairBtn = document.getElementById('pairBtn');
const pairingStatus = document.getElementById('pairingStatus');

// Initialize dashboard
document.addEventListener('DOMContentLoaded', () => {
    initializeDashboard();
    setupEventListeners();
    startAutoRefresh();
    connectWebSocket();
});

function initializeDashboard() {
    refreshDashboard();
}

function setupEventListeners() {
    // Job status filter
    document.getElementById('jobStatusFilter').addEventListener('change', (e) => {
        statusFilter = e.target.value;
        currentPage = 1;
        refreshJobs();
    });

    // Pairing form
    if (pairingForm) {
        pairingForm.addEventListener('submit', handlePairingSubmit);
    }

    // Auto-format pairing code input
    if (pairingCodeInput) {
        pairingCodeInput.addEventListener('input', function(e) {
            let value = e.target.value.replace(/\D/g, '');
            if (value.length > 6) value = value.slice(0, 6);
            e.target.value = value;
        });
    }
}

// Auto-refresh every 5 seconds
function startAutoRefresh() {
    refreshInterval = setInterval(() => {
        refreshDashboard();
        refreshCurrentProcessing();
    }, 5000);
    
    // Also refresh current processing more frequently (every 2 seconds)
    setInterval(() => {
        refreshCurrentProcessing();
    }, 2000);
}

// WebSocket connection for real-time updates
function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/admin`;
    
    try {
        wsConnection = new WebSocket(wsUrl);
        
        wsConnection.onopen = () => {
            updateConnectionStatus('connected');
        };
        
        wsConnection.onmessage = (event) => {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(data);
        };
        
        wsConnection.onclose = () => {
            updateConnectionStatus('disconnected');
            // Reconnect after 5 seconds
            setTimeout(connectWebSocket, 5000);
        };
        
        wsConnection.onerror = () => {
            updateConnectionStatus('error');
        };
    } catch (e) {
        console.log('WebSocket not available, using polling');
        updateConnectionStatus('polling');
    }
}

function handleWebSocketMessage(data) {
    if (data.type === 'job.progress' || data.type === 'job.completed' || data.type === 'job.failed') {
        refreshJobs();
    }
}

function updateConnectionStatus(status) {
    const statusDot = connectionStatus.querySelector('.status-dot');
    const statusText = connectionStatus.querySelector('.status-text');
    
    statusDot.className = 'status-dot';
    
    switch (status) {
        case 'connected':
            statusDot.classList.add('connected');
            statusText.textContent = 'Connected';
            break;
        case 'disconnected':
            statusText.textContent = 'Disconnected';
            break;
        case 'error':
            statusDot.classList.add('error');
            statusText.textContent = 'Error';
            break;
        case 'polling':
            statusDot.classList.add('connected');
            statusText.textContent = 'Polling';
            break;
        default:
            statusText.textContent = 'Connecting...';
    }
}

// Fetch dashboard data
async function refreshDashboard() {
    try {
        const response = await fetch('/admin/api/dashboard');
        const data = await response.json();
        
        if (data.success) {
            updateServerInfo(data.server);
            updateSystemMetrics(data.system);
            updateGPUStatus(data.gpu);
            updateModelStatus(data.model);
            updateJobStats(data.jobs);
            updateDevices(data.devices);
            updateLastUpdate();
            updateConnectionStatus('connected');
        }
    } catch (error) {
        console.error('Failed to refresh dashboard:', error);
        updateConnectionStatus('error');
    }
    
    // Also refresh jobs list
    refreshJobs();
}

function updateServerInfo(server) {
    serverInfo.querySelector('.server-address').textContent = 
        `${server.host}:${server.port}`;
}

function updateSystemMetrics(system) {
    // CPU
    document.getElementById('cpuUsage').textContent = `${system.cpu_percent.toFixed(1)}%`;
    document.getElementById('cpuBar').style.width = `${system.cpu_percent}%`;
    
    // Memory
    document.getElementById('memoryUsage').textContent = `${system.memory_percent.toFixed(1)}%`;
    document.getElementById('memoryBar').style.width = `${system.memory_percent}%`;
    
    // Storage
    document.getElementById('storageUsed').textContent = `${system.disk_used_gb.toFixed(1)} GB`;
    document.getElementById('storageTotal').textContent = `${system.disk_total_gb.toFixed(1)} GB`;
    document.getElementById('storageBar').style.width = `${system.disk_percent}%`;
}

function updateGPUStatus(gpu) {
    const gpuStatus = document.getElementById('gpuStatus');
    const gpuDetail = document.getElementById('gpuDetail');
    
    if (gpu.available) {
        gpuStatus.textContent = gpu.cuda_available ? 'CUDA' : 'Available';
        gpuDetail.textContent = `${gpu.name} (${gpu.vram_total_mb} MB)`;
    } else {
        gpuStatus.textContent = 'CPU Only';
        gpuDetail.textContent = 'No GPU detected';
    }
}

function updateModelStatus(model) {
    const modelStatus = document.getElementById('modelStatus');
    const modelDetail = document.getElementById('modelDetail');
    
    if (model.loaded) {
        modelStatus.textContent = 'Loaded';
        modelDetail.textContent = `${model.name} (${model.quantization})`;
    } else {
        modelStatus.textContent = 'Not Loaded';
        modelDetail.textContent = 'No model loaded';
    }
}

function updateJobStats(jobs) {
    const stats = jobs.status_counts;
    
    jobStats.innerHTML = `
        <div class="job-stat queued">
            <span class="count">${stats.queued || 0}</span>
            <span class="label">Queued</span>
        </div>
        <div class="job-stat processing">
            <span class="count">${stats.processing || 0}</span>
            <span class="label">Processing</span>
        </div>
        <div class="job-stat completed">
            <span class="count">${stats.completed || 0}</span>
            <span class="label">Completed</span>
        </div>
        <div class="job-stat failed">
            <span class="count">${stats.failed || 0}</span>
            <span class="label">Failed</span>
        </div>
    `;
}

function updateDevices(devices) {
    document.getElementById('deviceCount').textContent = `${devices.length} device${devices.length !== 1 ? 's' : ''}`;
    
    if (devices.length === 0) {
        devicesList.innerHTML = '<div class="empty-state">No devices paired</div>';
        return;
    }
    
    devicesList.innerHTML = devices.map(device => `
        <div class="device-item">
            <div class="device-icon">📱</div>
            <div class="device-info">
                <div class="device-name">${escapeHtml(device.device_name)}</div>
                <div class="device-meta">
                    ID: ${device.device_id.substring(0, 8)}... • 
                    Last: ${formatDate(device.last_used)}
                </div>
            </div>
            <div class="device-status">Online</div>
        </div>
    `).join('');
}

// Fetch and display jobs
async function refreshJobs() {
    try {
        let url = `/admin/api/jobs?page=${currentPage}&page_size=${pageSize}`;
        if (statusFilter) {
            url += `&status_filter=${statusFilter}`;
        }
        
        const response = await fetch(url);
        const data = await response.json();
        
        if (data.success) {
            renderJobs(data.jobs);
            renderPagination(data.total_count);
        }
    } catch (error) {
        console.error('Failed to refresh jobs:', error);
        jobsList.innerHTML = '<div class="empty-state">Failed to load jobs</div>';
    }
}

function renderJobs(jobs) {
    if (jobs.length === 0) {
        jobsList.innerHTML = '<div class="empty-state">No jobs found</div>';
        return;
    }
    
    jobsList.innerHTML = jobs.map(job => `
        <div class="job-item" data-job-id="${job.job_id}">
            <span class="job-status-badge ${job.status.toLowerCase()}">${job.status}</span>
            <div class="job-info">
                <div class="job-id">${job.job_id.substring(0, 8)}...</div>
                <div class="job-meta">
                    ${job.folder_count} folder${job.folder_count !== 1 ? 's' : ''} • 
                    Created: ${formatDate(job.created_at)}
                    ${job.error_message ? `<br><span style="color: var(--danger)">Error: ${escapeHtml(job.error_message.substring(0, 50))}...</span>` : ''}
                </div>
            </div>
            <div class="job-progress">
                <div class="job-progress-bar">
                    <div class="job-progress-fill" style="width: ${job.progress}%"></div>
                </div>
                <div class="job-progress-text">${job.progress.toFixed(0)}%</div>
            </div>
            <div class="job-actions">
                ${getJobActions(job)}
            </div>
        </div>
    `).join('');
}

function getJobActions(job) {
    const status = job.status.toLowerCase();
    let actions = [];
    
    // Always show view details button
    actions.push(`<button class="btn btn-secondary btn-sm" onclick="viewJobDetails('${job.job_id}')">👁️ Details</button>`);
    
    if (status === 'queued' || status === 'processing') {
        actions.push(`<button class="btn btn-danger btn-sm" onclick="cancelJob('${job.job_id}')">Cancel</button>`);
    }
    
    if (status === 'failed' || status === 'cancelled') {
        actions.push(`<button class="btn btn-secondary btn-sm" onclick="retryJob('${job.job_id}')">Retry</button>`);
    }
    
    if (status === 'completed' || status === 'failed' || status === 'cancelled') {
        actions.push(`<button class="btn btn-secondary btn-sm" onclick="deleteJob('${job.job_id}')">Delete</button>`);
    }
    
    return actions.join('');
}

function renderPagination(totalCount) {
    const totalPages = Math.ceil(totalCount / pageSize);
    const pagination = document.getElementById('jobsPagination');
    
    if (totalPages <= 1) {
        pagination.innerHTML = '';
        return;
    }
    
    let html = '';
    
    // Previous button
    html += `<button ${currentPage === 1 ? 'disabled' : ''} onclick="goToPage(${currentPage - 1})">←</button>`;
    
    // Page numbers
    for (let i = 1; i <= totalPages; i++) {
        if (i === 1 || i === totalPages || (i >= currentPage - 2 && i <= currentPage + 2)) {
            html += `<button class="${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
        } else if (i === currentPage - 3 || i === currentPage + 3) {
            html += '<span>...</span>';
        }
    }
    
    // Next button
    html += `<button ${currentPage === totalPages ? 'disabled' : ''} onclick="goToPage(${currentPage + 1})">→</button>`;
    
    pagination.innerHTML = html;
}

function goToPage(page) {
    currentPage = page;
    refreshJobs();
}

// Job actions
async function cancelJob(jobId) {
    if (!confirm('Are you sure you want to cancel this job?')) return;
    
    try {
        const response = await fetch(`/admin/api/jobs/${jobId}`, {
            method: 'DELETE'
        });
        const data = await response.json();
        
        if (data.success) {
            showNotification('Job cancelled successfully', 'success');
            refreshJobs();
            refreshDashboard();
        } else {
            showNotification(data.message || 'Failed to cancel job', 'error');
        }
    } catch (error) {
        showNotification('Failed to cancel job', 'error');
    }
}

async function retryJob(jobId) {
    try {
        const response = await fetch(`/admin/api/jobs/${jobId}/retry`, {
            method: 'POST'
        });
        const data = await response.json();
        
        if (data.success) {
            showNotification('Job queued for retry', 'success');
            refreshJobs();
            refreshDashboard();
        } else {
            showNotification(data.message || 'Failed to retry job', 'error');
        }
    } catch (error) {
        showNotification('Failed to retry job', 'error');
    }
}

async function deleteJob(jobId) {
    if (!confirm('Are you sure you want to permanently delete this job?')) return;
    
    try {
        const response = await fetch(`/admin/api/jobs/${jobId}/permanent`, {
            method: 'DELETE'
        });
        const data = await response.json();
        
        if (data.success) {
            showNotification('Job deleted successfully', 'success');
            refreshJobs();
            refreshDashboard();
        } else {
            showNotification(data.message || 'Failed to delete job', 'error');
        }
    } catch (error) {
        showNotification('Failed to delete job', 'error');
    }
}

// Storage cleanup
async function cleanupStorage() {
    if (!confirm('This will delete old completed jobs and orphaned files. Continue?')) return;
    
    try {
        const response = await fetch('/admin/api/storage/cleanup', {
            method: 'POST'
        });
        const data = await response.json();
        
        if (data.success) {
            showNotification(data.message, 'success');
            refreshDashboard();
        } else {
            showNotification('Failed to cleanup storage', 'error');
        }
    } catch (error) {
        showNotification('Failed to cleanup storage', 'error');
    }
}

// View logs
async function viewLogs() {
    openModal('logsModal');
    document.getElementById('logsContent').textContent = 'Loading...';
    
    try {
        const response = await fetch('/admin/api/logs?lines=200');
        const data = await response.json();
        
        if (data.success) {
            document.getElementById('logsContent').textContent = data.logs.join('\n') || 'No logs available';
        } else {
            document.getElementById('logsContent').textContent = 'Failed to load logs';
        }
    } catch (error) {
        document.getElementById('logsContent').textContent = 'Failed to load logs: ' + error.message;
    }
}

// Modal functions
function openModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

// Close modal on outside click
document.querySelectorAll('.modal').forEach(modal => {
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('active');
        }
    });
});

// Pairing functionality
async function handlePairingSubmit(e) {
    e.preventDefault();
    
    const pairingCode = pairingCodeInput.value.trim();
    if (pairingCode.length !== 6) {
        showPairingStatus('Please enter a 6-digit pairing code', 'error');
        return;
    }

    await submitPairingCode(pairingCode);
}

async function submitPairingCode(pairingCode) {
    try {
        pairBtn.disabled = true;
        pairBtn.innerHTML = '<div class="loading-spinner"></div>Pairing...';
        showPairingStatus('Processing pairing code...', 'waiting');

        const response = await fetch('/api/pair/complete', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                pairingCode: pairingCode,
                deviceName: 'Mobile Device'
            })
        });

        const data = await response.json();

        if (response.ok && data.success) {
            showPairingStatus(`✅ Device paired successfully! Device ID: ${data.deviceId}`, 'success');
            pairingCodeInput.value = '';
            refreshDashboard(); // Refresh to update device list
        } else {
            showPairingStatus(`❌ Pairing failed: ${data.message || 'Unknown error'}`, 'error');
        }
    } catch (error) {
        console.error('Pairing error:', error);
        showPairingStatus(`❌ Connection error: ${error.message}`, 'error');
    } finally {
        pairBtn.disabled = false;
        pairBtn.innerHTML = 'Pair Device';
    }
}

function showPairingStatus(message, type) {
    if (pairingStatus) {
        pairingStatus.textContent = message;
        pairingStatus.className = `pairing-status ${type}`;
    }
}

// Utility functions
function formatDate(dateString) {
    if (!dateString) return '--';
    const date = new Date(dateString);
    return date.toLocaleString();
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function updateLastUpdate() {
    document.getElementById('lastUpdate').textContent = 
        `Last updated: ${new Date().toLocaleTimeString()}`;
}

function showNotification(message, type = 'info') {
    // Simple notification - could be enhanced with a toast library
    alert(message);
}

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
    if (wsConnection) {
        wsConnection.close();
    }
});

// Refresh current processing status
async function refreshCurrentProcessing() {
    try {
        const response = await fetch('/admin/api/processing/current');
        const data = await response.json();
        
        const container = document.getElementById('currentProcessing');
        
        if (data.success && data.is_processing && data.current_job) {
            const job = data.current_job;
            container.style.display = 'block';
            
            document.getElementById('processingTask').textContent = job.current_task || 'Processing...';
            document.getElementById('processingImage').textContent = job.current_image ? `Current: ${job.current_image}` : '';
            document.getElementById('processingProgressBar').style.width = `${job.progress_percent}%`;
            document.getElementById('processingPercent').textContent = `${job.progress_percent.toFixed(1)}%`;
            document.getElementById('imagesProcessed').textContent = job.images_processed || 0;
            document.getElementById('totalImages').textContent = job.total_images || 0;
            document.getElementById('currentFolder').textContent = job.current_folder || '-';
            
            if (job.eta_seconds) {
                const minutes = Math.floor(job.eta_seconds / 60);
                const seconds = job.eta_seconds % 60;
                document.getElementById('processingETA').textContent = `ETA: ${minutes}m ${seconds}s`;
            } else {
                document.getElementById('processingETA').textContent = '';
            }
        } else {
            container.style.display = 'none';
        }
    } catch (error) {
        console.error('Failed to refresh current processing:', error);
    }
}

// View job details with uploaded images
async function viewJobDetails(jobId) {
    openModal('jobModal');
    document.getElementById('jobModalContent').innerHTML = '<div class="loading">Loading job details...</div>';
    
    try {
        const response = await fetch(`/admin/api/jobs/${jobId}/details`);
        const data = await response.json();
        
        if (data.success) {
            const job = data.job;
            const images = data.uploaded_images || [];
            
            let html = `
                <div class="job-details">
                    <div class="job-detail-row">
                        <span class="label">Job ID:</span>
                        <span class="value">${job.job_id}</span>
                    </div>
                    <div class="job-detail-row">
                        <span class="label">Status:</span>
                        <span class="value job-status-badge ${job.status.toLowerCase()}">${job.status}</span>
                    </div>
                    <div class="job-detail-row">
                        <span class="label">Progress:</span>
                        <span class="value">${(job.progress * 100).toFixed(1)}%</span>
                    </div>
                    <div class="job-detail-row">
                        <span class="label">Created:</span>
                        <span class="value">${formatDate(job.created_at)}</span>
                    </div>
                    ${job.started_at ? `
                    <div class="job-detail-row">
                        <span class="label">Started:</span>
                        <span class="value">${formatDate(job.started_at)}</span>
                    </div>
                    ` : ''}
                    ${job.completed_at ? `
                    <div class="job-detail-row">
                        <span class="label">Completed:</span>
                        <span class="value">${formatDate(job.completed_at)}</span>
                    </div>
                    ` : ''}
                    ${job.error_message ? `
                    <div class="job-detail-row error">
                        <span class="label">Error:</span>
                        <span class="value">${escapeHtml(job.error_message)}</span>
                    </div>
                    ` : ''}
                    
                    <h4>📁 Folders (${job.folders.length})</h4>
                    <div class="folders-list">
                        ${job.folders.map(folder => `
                            <div class="folder-item">
                                <span class="folder-name">${escapeHtml(folder.name)}</span>
                                <span class="folder-stats">${folder.image_count} images, ${(folder.total_size_bytes / 1024 / 1024).toFixed(2)} MB</span>
                            </div>
                        `).join('')}
                    </div>
                    
                    ${images.length > 0 ? `
                    <h4>🖼️ Uploaded Images (${images.length})</h4>
                    <div class="images-preview">
                        ${images.map(img => `
                            <div class="image-thumb" title="${escapeHtml(img.filename)}">
                                <img src="${img.thumbnail}" alt="${escapeHtml(img.filename)}" />
                                <span class="image-name">${escapeHtml(img.filename)}</span>
                            </div>
                        `).join('')}
                    </div>
                    ` : '<p>No uploaded images found</p>'}
                    
                    ${job.processing_details && job.processing_details.current_task ? `
                    <h4>⚙️ Processing Details</h4>
                    <div class="processing-info">
                        <div>Current Task: ${escapeHtml(job.processing_details.current_task)}</div>
                        ${job.processing_details.current_image ? `<div>Current Image: ${escapeHtml(job.processing_details.current_image)}</div>` : ''}
                        <div>Progress: ${job.processing_details.images_processed} / ${job.processing_details.total_images} images</div>
                    </div>
                    ` : ''}
                    
                    ${job.results ? `
                    <h4>📊 Results</h4>
                    <pre class="results-json">${JSON.stringify(job.results, null, 2)}</pre>
                    ` : ''}
                </div>
            `;
            
            document.getElementById('jobModalContent').innerHTML = html;
        } else {
            document.getElementById('jobModalContent').innerHTML = `<div class="error">Failed to load job details: ${data.error || 'Unknown error'}</div>`;
        }
    } catch (error) {
        document.getElementById('jobModalContent').innerHTML = `<div class="error">Failed to load job details: ${error.message}</div>`;
    }
}

// View all uploaded images for a job
async function viewJobImages(jobId) {
    openModal('imagesModal');
    document.getElementById('imagesGrid').innerHTML = '<div class="loading">Loading images...</div>';
    
    try {
        const response = await fetch(`/admin/api/jobs/${jobId}/details`);
        const data = await response.json();
        
        if (data.success && data.uploaded_images && data.uploaded_images.length > 0) {
            const images = data.uploaded_images;
            
            let html = images.map(img => `
                <div class="image-card">
                    <img src="${img.thumbnail}" alt="${escapeHtml(img.filename)}" onclick="window.open('${img.path}', '_blank')" />
                    <div class="image-info">
                        <span class="filename">${escapeHtml(img.filename)}</span>
                        <span class="filesize">${(img.size_bytes / 1024).toFixed(1)} KB</span>
                    </div>
                </div>
            `).join('');
            
            document.getElementById('imagesGrid').innerHTML = html;
        } else {
            document.getElementById('imagesGrid').innerHTML = '<div class="empty-state">No images found for this job</div>';
        }
    } catch (error) {
        document.getElementById('imagesGrid').innerHTML = `<div class="error">Failed to load images: ${error.message}</div>`;
    }
}
