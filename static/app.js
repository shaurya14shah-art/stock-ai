let ws = null;

const elements = {
    statusDot: document.querySelector('.dot'),
    statusText: document.querySelector('.status-indicator span'),
    botLog: document.getElementById('bot-log'),
    chatHistory: document.getElementById('chat-history'),
    thoughtsContainer: document.getElementById('thoughts-container'),
    input: document.getElementById('chat-input'),
    sendBtn: document.getElementById('send-btn'),
    metrics: {
        prompt: document.getElementById('metric-prompt'),
        thoughts: document.getElementById('metric-thoughts'),
        candidates: document.getElementById('metric-candidates'),
        total: document.getElementById('metric-total')
    }
};

let currentThoughtBlock = null;
let currentMessageBlock = null;

function connectWebSocket() {
    ws = new WebSocket(`ws://${window.location.host}/ws/chat`);

    ws.onopen = () => {
    elements.statusDot.classList.add('active');
    elements.statusText.textContent = "Neural Link Established";
};

ws.onclose = () => {
    elements.statusDot.classList.remove('active');
    elements.statusText.textContent = "Connection Lost";
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    switch(data.type) {
        case 'bot_deploy':
            removePlaceholder(elements.botLog);
            appendBotLog(`Deploying [${data.bot}]\nArgs: ${data.args}`, 'deploy');
            break;
            
        case 'bot_result':
            appendBotLog(`Result: ${data.result}`, 'result');
            break;
            
        case 'thought':
            removePlaceholder(elements.thoughtsContainer);
            if (!currentThoughtBlock) {
                currentThoughtBlock = document.createElement('div');
                elements.thoughtsContainer.appendChild(currentThoughtBlock);
            }
            // Simple appending for streaming text
            currentThoughtBlock.appendChild(document.createTextNode(data.content));
            scrollToBottom(elements.thoughtsContainer);
            break;
            
        case 'message':
            if (!currentMessageBlock) {
                currentMessageBlock = document.createElement('div');
                currentMessageBlock.className = 'message ai';
                currentMessageBlock.innerHTML = '<strong>QUANTA AI:</strong> <span class="content"></span>';
                elements.chatHistory.appendChild(currentMessageBlock);
            }
            const contentSpan = currentMessageBlock.querySelector('.content');
            // We append raw text and parse markdown on turn_end for simplicity, 
            // or just append text directly. 
            contentSpan.dataset.raw = (contentSpan.dataset.raw || '') + data.content;
            contentSpan.innerHTML = marked.parse(contentSpan.dataset.raw);
            scrollToBottom(elements.chatHistory);
            break;
            
        case 'metrics':
            animateValue(elements.metrics.prompt, data.prompt);
            animateValue(elements.metrics.thoughts, data.thoughts);
            animateValue(elements.metrics.candidates, data.candidates);
            animateValue(elements.metrics.total, data.total);
            break;
            
        case 'turn_end':
            currentThoughtBlock = null;
            currentMessageBlock = null;
            elements.input.disabled = false;
            elements.input.focus();
            break;
    }
};
}

function sendMessage() {
    const text = elements.input.value.trim();
    if (!text) return;
    
    // Disable input while processing
    elements.input.disabled = true;
    
    // Add user message to chat
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message user';
    msgDiv.innerHTML = `<strong>USER:</strong> ${text}`;
    elements.chatHistory.appendChild(msgDiv);
    scrollToBottom(elements.chatHistory);
    
    // Clear thoughts for new turn
    elements.thoughtsContainer.innerHTML = '';
    
    // Send to server
    ws.send(JSON.stringify({ message: text }));
    elements.input.value = '';
}

function appendBotLog(text, type) {
    const div = document.createElement('div');
    div.className = `bot-log-item ${type}`;
    div.innerText = text;
    elements.botLog.appendChild(div);
    scrollToBottom(elements.botLog);
}

function removePlaceholder(container) {
    const p = container.querySelector('.placeholder');
    if (p) p.remove();
}

function scrollToBottom(el) {
    el.scrollTop = el.scrollHeight;
}

// Simple number animation for metrics
function animateValue(obj, end) {
    const start = parseInt(obj.innerText) || 0;
    const duration = 500;
    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        obj.innerHTML = Math.floor(progress * (end - start) + start);
        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

elements.sendBtn.addEventListener('click', sendMessage);
elements.input.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

const botToggle = document.getElementById('bot-toggle');
const botStatusText = document.getElementById('bot-status-text');

botToggle.addEventListener('change', (e) => {
    if (e.target.checked) {
        botStatusText.textContent = "Bot Online";
        botStatusText.style.color = "var(--accent-color)";
        connectWebSocket();
    } else {
        botStatusText.textContent = "Bot Offline";
        botStatusText.style.color = "#ccc";
        if (ws) {
            ws.close();
            ws = null;
        }
    }
});
