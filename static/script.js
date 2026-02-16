document.addEventListener('DOMContentLoaded', () => {
    const input = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const chatBox = document.getElementById('chat-box');

    function appendMessage(role, content) {
        const msgDiv = document.createElement('div');
        msgDiv.classList.add('message', role);
        // Simple markdown parsing (bold, code)
        let formatted = content
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/`(.*?)`/g, '<code>$1</code>')
            .replace(/\n/g, '<br>');
        msgDiv.innerHTML = formatted;
        chatBox.appendChild(msgDiv);
        chatBox.scrollTop = chatBox.scrollHeight;
        return msgDiv;
    }

    function appendToolLog(toolName, args) {
        const logDiv = document.createElement('div');
        logDiv.classList.add('tool-log');

        let argsStr = JSON.stringify(args);
        if (argsStr.length > 50) argsStr = argsStr.substring(0, 50) + "...";

        logDiv.innerHTML = `<i class="fa-solid fa-gear fa-spin"></i> Running: <code>${toolName}</code> <span style="font-size:0.75em; opacity:0.7">${argsStr}</span>`;
        chatBox.appendChild(logDiv);
        chatBox.scrollTop = chatBox.scrollHeight;
        return logDiv;
    }

    async function sendMessage() {
        const text = input.value.trim();
        if (!text) return;

        // UI Updates
        appendMessage('user', text);
        input.value = '';
        input.disabled = true;
        sendBtn.disabled = true;

        try {
            const response = await fetch('/stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text })
            });

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let aiMessageDiv = null;
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n\n');
                buffer = lines.pop(); // Keep the last incomplete chunk

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        try {
                            const jsonStr = line.substring(6);
                            const data = JSON.parse(jsonStr);

                            if (data.type === 'status') {
                                console.log('Status:', data.content);
                            }
                            else if (data.type === 'tool_start') {
                                appendToolLog(data.tool, data.args);
                            }
                            else if (data.type === 'tool_end') {
                                const logs = document.querySelectorAll('.tool-log');
                                if (logs.length > 0) {
                                    const lastLog = logs[logs.length - 1];
                                    lastLog.innerHTML = `<i class="fa-solid fa-check" style="color:#22c55e"></i> Finished: <code>${data.tool}</code>`;

                                    // --- RENDER OUTPUT ---
                                    if (data.result) {
                                        const details = document.createElement('details');
                                        details.style.marginTop = "8px";
                                        details.style.width = "100%";

                                        const summary = document.createElement('summary');
                                        summary.textContent = "Show Output";
                                        summary.style.cursor = "pointer";
                                        summary.style.color = "#94a3b8"; // Muted text color
                                        summary.style.fontSize = "0.8rem";
                                        summary.style.userSelect = "none";
                                        summary.style.outline = "none";

                                        const pre = document.createElement('pre');
                                        pre.style.background = "rgba(0,0,0,0.3)";
                                        pre.style.padding = "10px";
                                        pre.style.borderRadius = "6px";
                                        pre.style.overflowX = "auto";
                                        pre.style.color = "#cbd5e1"; // Light text
                                        pre.style.marginTop = "5px";
                                        pre.style.fontSize = "0.85rem";
                                        pre.style.whiteSpace = "pre-wrap";
                                        pre.style.border = "1px solid rgba(255,255,255,0.05)";
                                        pre.textContent = data.result;

                                        details.appendChild(summary);
                                        details.appendChild(pre);
                                        lastLog.appendChild(details);
                                        lastLog.style.flexDirection = "column";
                                        lastLog.style.alignItems = "flex-start"; // Align left for multiline content

                                        // Auto-expand mostly
                                        details.open = true;
                                    }
                                }
                            }
                            else if (data.type === 'final') {
                                if (!aiMessageDiv) {
                                    aiMessageDiv = appendMessage('ai', data.content);
                                } else {
                                    // If streaming text chunks
                                    aiMessageDiv.innerHTML += data.content.replace(/\n/g, '<br>');
                                }
                            }
                            else if (data.type === 'error') {
                                appendMessage('ai', `Error: ${data.content}`);
                            }
                        } catch (e) {
                            console.error("Error parsing stream:", e);
                        }
                    }
                }
            }
        } catch (err) {
            console.error(err);
            appendMessage('ai', 'Error connecting to server.');
        } finally {
            input.disabled = false;
            sendBtn.disabled = false;
            input.focus();
        }
    }

    sendBtn.addEventListener('click', sendMessage);
    input.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });
});
