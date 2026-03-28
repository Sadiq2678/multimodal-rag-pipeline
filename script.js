// Configuration
const API_BASE_URL = 'http://localhost:8000';

// State
let currentDocument = null;
let documents = [];
let selectedDocumentId = null;

// DOM Elements
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const uploadStatus = document.getElementById('uploadStatus');
const uploadProgress = document.getElementById('uploadProgress');
const uploadProgressBar = document.getElementById('uploadProgressBar');
const documentsList = document.getElementById('documentsList');
const noDocumentState = document.getElementById('noDocumentState');
const chatContainer = document.getElementById('chatContainer');
const messagesArea = document.getElementById('messagesArea');
const queryInput = document.getElementById('queryInput');
const sendBtn = document.getElementById('sendBtn');
const sourcesCheckbox = document.getElementById('sourcesCheckbox');
const loadingOverlay = document.getElementById('loadingOverlay');
const loadingText = document.getElementById('loadingText');
const clearDocBtn = document.getElementById('clearDocBtn');
const selectedDocName = document.getElementById('selectedDocName');
const selectedDocChunks = document.getElementById('selectedDocChunks');

// ============================================
// Upload Handling
// ============================================

uploadZone.addEventListener('click', () => fileInput.click());

uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('dragover');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFileUpload(files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFileUpload(e.target.files[0]);
    }
});

async function handleFileUpload(file) {
    if (!file.name.endsWith('.pdf')) {
        showStatus('Only PDF files are supported', 'error', uploadStatus);
        return;
    }

    uploadStatus.style.display = 'none';
    uploadProgress.style.display = 'block';
    uploadProgressBar.style.width = '0%';

    const formData = new FormData();
    formData.append('file', file);

    try {
        showLoading('Uploading and processing document...');

        const response = await fetch(`${API_BASE_URL}/upload`, {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Upload failed');
        }

        const data = await response.json();
        
        // Simulate progress
        for (let i = uploadProgressBar.offsetWidth; i < 100; i += 10) {
            uploadProgressBar.style.width = i + '%';
            await new Promise(resolve => setTimeout(resolve, 50));
        }
        uploadProgressBar.style.width = '100%';

        showStatus(
            `✓ Uploaded "${data.filename}" with ${data.chunks_created} chunks`,
            'success',
            uploadStatus
        );
        
        uploadProgress.style.display = 'none';
        fileInput.value = '';

        // Load the updated documents list
        await loadDocuments();
        
        hideLoading();
    } catch (error) {
        console.error('Upload error:', error);
        showStatus(`Error: ${error.message}`, 'error', uploadStatus);
        uploadProgress.style.display = 'none';
        hideLoading();
    }
}

// ============================================
// Document Management
// ============================================

async function loadDocuments() {
    try {
        const response = await fetch(`${API_BASE_URL}/documents`);
        if (!response.ok) throw new Error('Failed to load documents');
        
        documents = await response.json();
        renderDocumentsList();
    } catch (error) {
        console.error('Load documents error:', error);
    }
}

function renderDocumentsList() {
    if (documents.length === 0) {
        documentsList.innerHTML = '<p class="empty-state">No documents yet</p>';
        return;
    }

    documentsList.innerHTML = documents.map(doc => `
        <div class="document-item ${doc.document_id === selectedDocumentId ? 'active' : ''}" data-doc-id="${doc.document_id}">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                <div style="flex: 1;">
                    <div class="document-name">${escapeHtml(doc.filename)}</div>
                    <div class="document-meta">${doc.chunk_count} chunks • ${new Date(doc.uploaded_at).toLocaleDateString()}</div>
                </div>
                <button class="btn-delete" onclick="deleteDocument('${doc.document_id}', event)">🗑️</button>
            </div>
        </div>
    `).join('');

    // Add click handlers
    document.querySelectorAll('.document-item').forEach(item => {
        item.addEventListener('click', (e) => {
            if (!e.target.closest('.btn-delete')) {
                selectDocument(item.dataset.docId);
            }
        });
    });
}

function selectDocument(docId) {
    selectedDocumentId = docId;
    const doc = documents.find(d => d.document_id === docId);
    
    if (doc) {
        currentDocument = doc;
        selectedDocName.textContent = doc.filename;
        selectedDocChunks.textContent = `${doc.chunk_count} chunks`;
        
        noDocumentState.style.display = 'none';
        chatContainer.style.display = 'flex';
        messagesArea.innerHTML = '';
        queryInput.disabled = false;
        sendBtn.disabled = false;
        queryInput.focus();
    }
    
    renderDocumentsList();
}

async function deleteDocument(docId, event) {
    event.stopPropagation();
    
    if (!confirm('Are you sure you want to delete this document?')) return;

    try {
        showLoading('Deleting document...');
        
        const response = await fetch(`${API_BASE_URL}/documents/${docId}`, {
            method: 'DELETE',
        });

        if (!response.ok) throw new Error('Failed to delete document');

        if (selectedDocumentId === docId) {
            clearDocumentSelection();
        }

        await loadDocuments();
        hideLoading();
    } catch (error) {
        console.error('Delete error:', error);
        hideLoading();
        alert('Failed to delete document: ' + error.message);
    }
}

function clearDocumentSelection() {
    selectedDocumentId = null;
    currentDocument = null;
    
    chatContainer.style.display = 'none';
    noDocumentState.style.display = 'flex';
    messagesArea.innerHTML = '';
    queryInput.disabled = true;
    sendBtn.disabled = true;
    queryInput.value = '';
    
    renderDocumentsList();
}

clearDocBtn.addEventListener('click', clearDocumentSelection);

// ============================================
// Chat & Query Handling
// ============================================

queryInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendQuery();
    }
});

sendBtn.addEventListener('click', sendQuery);

async function sendQuery() {
    const query = queryInput.value.trim();
    
    if (!query || !selectedDocumentId) return;
    
    // Add user message
    addMessage(query, 'user');
    queryInput.value = '';
    queryInput.disabled = true;
    sendBtn.disabled = true;

    try {
        showLoading('Getting answer...');

        // Add loading message
        const loadingMsgId = addMessage('Thinking...', 'loading');

        const response = await fetch(
            `${API_BASE_URL}/documents/${selectedDocumentId}/query`,
            {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    query: query,
                    include_sources: sourcesCheckbox.checked,
                }),
            }
        );

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Query failed');
        }

        const data = await response.json();
        
        // Remove loading message
        const loadingElem = document.getElementById(loadingMsgId);
        if (loadingElem) loadingElem.remove();

        // Add AI response
        let responseContent = data.answer;
        if (data.sources && data.sources.length > 0) {
            responseContent += '\n\n---\n';
            responseContent += `📚 **Sources (${data.sources.length})**\n`;
            data.sources.forEach((source, idx) => {
                responseContent += `\n**Chunk ${source.chunk_index}:**\n${source.preview}...`;
            });
        }
        
        responseContent += `\n\n_Model: ${data.model_used}_`;

        addMessage(responseContent, 'assistant');

        hideLoading();
    } catch (error) {
        console.error('Query error:', error);
        addMessage(`Error: ${error.message}`, 'error');
        hideLoading();
    } finally {
        queryInput.disabled = false;
        sendBtn.disabled = false;
        queryInput.focus();
    }
}

function addMessage(text, role) {
    const messageId = 'msg-' + Date.now();
    const messageEl = document.createElement('div');
    messageEl.id = messageId;
    messageEl.className = `message ${role}`;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    
    if (role === 'assistant' || role === 'error') {
        // Parse markdown-like syntax
        contentDiv.innerHTML = parseMessageContent(text);
    } else {
        contentDiv.textContent = text;
    }
    
    messageEl.appendChild(contentDiv);
    messagesArea.appendChild(messageEl);
    messagesArea.scrollTop = messagesArea.scrollHeight;
    
    return messageId;
}

function parseMessageContent(text) {
    // Escape HTML
    text = escapeHtml(text);
    
    // Parse bold
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Parse italic
    text = text.replace(/\*(.*?)\*/g, '<em>$1</em>');
    
    // Parse line breaks
    text = text.replace(/\n/g, '<br>');
    
    // Parse links (keep if any)
    text = text.replace(/\[(.*?)\]\((.*?)\)/g, '<a href="$2" target="_blank">$1</a>');
    
    return text;
}

// ============================================
// Utility Functions
// ============================================

function showStatus(message, type, element) {
    element.textContent = message;
    element.className = `status-message ${type}`;
    element.style.display = 'block';
    
    if (type === 'success') {
        setTimeout(() => {
            element.style.display = 'none';
        }, 3000);
    }
}

function showLoading(message = 'Loading...') {
    loadingText.textContent = message;
    loadingOverlay.style.display = 'flex';
}

function hideLoading() {
    loadingOverlay.style.display = 'none';
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ============================================
// Initialize
// ============================================

async function init() {
    try {
        // Check API health
        const healthResponse = await fetch(`${API_BASE_URL}/health`);
        if (!healthResponse.ok) {
            throw new Error('API is not responding');
        }
        
        // Load documents on startup
        await loadDocuments();
    } catch (error) {
        console.error('Initialization error:', error);
        alert('Failed to connect to API. Make sure the server is running on ' + API_BASE_URL);
    }
}

// Start the app
init();
