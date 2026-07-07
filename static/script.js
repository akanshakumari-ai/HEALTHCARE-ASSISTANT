document.addEventListener('DOMContentLoaded', () => {
    const chatMessages   = document.getElementById('chatMessages');
    const userInput      = document.getElementById('userInput');
    const sendBtn        = document.getElementById('sendBtn');
    const newChatBtn     = document.getElementById('newChatBtn');
    const tabs           = document.querySelectorAll('.nav-tab');
    const tabViews       = document.querySelectorAll('.tab-view');
    const viewTitle      = document.getElementById('viewTitle');
    const viewSubtitle   = document.getElementById('viewSubtitle');
    const emergencyBanner= document.getElementById('emergencyBanner');
    const emergencyText  = document.getElementById('emergencyBannerText');
    const notifDot       = document.getElementById('notifDot');

    const WELCOME_HTML = `
        <div class="message assistant">
            <div class="message-avatar"><i class="fa-solid fa-robot"></i></div>
            <div class="message-content">
                <div class="message-header"><span class="agent-badge">System</span></div>
                <p>Hello John (ID: P001)! I'm Aura, your AI-powered hospital assistant. I coordinate multiple specialized agents to help you — describe your symptoms, ask a medical question, or request an appointment. How can I help you today?</p>
            </div>
        </div>`;

    // ── Markdown formatter ────────────────────────────────────────────
    const formatText = (text) =>
        text
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g,     '<em>$1</em>')
            .replace(/\n/g,            '<br>');

    // ── Agent pipeline colour mapping ─────────────────────────────────
    const AGENT_COLORS = {
        'symptom analysis':        '#ef4444',
        'patient records':         '#10b981',
        'doctor search':           '#3b82f6',
        'lab reports':             '#f59e0b',
        'clinical knowledge (rag)':'#8b5cf6',
        'emergency triage':        '#dc2626',
        'lab scheduling':          '#06b6d4',
        'appointment booking':     '#f97316',
        'notification':            '#64748b',
        'summary & validation':    '#6366f1',
    };

    const agentColor = (name) => {
        const base = name.toLowerCase().replace(/ \[.*\]$/, '');
        return AGENT_COLORS[base] || '#64748b';
    };

    // ── Build agent pipeline trace HTML ──────────────────────────────
    const buildTraceHTML = (trace, recoveryLog) => {
        if (!trace || trace.length === 0) return '';
        const recoveredAgents = new Set(
            (recoveryLog || []).map(r => r.split(':')[0].toLowerCase().trim())
        );
        const steps = trace.map((step, i) => {
            const isRecovered = step.includes('[recovered]') || step.includes('[timed out]') || step.includes('[failed]');
            const cleanStep   = step.replace(/ \[.*\]$/, '');
            const color       = agentColor(cleanStep);
            const recoveryIcon = isRecovered
                ? `<i class="fa-solid fa-rotate-right trace-recover-icon" title="Agent recovered via fallback"></i>`
                : '';
            const arrow = i < trace.length - 1
                ? '<div class="trace-arrow"><i class="fa-solid fa-arrow-right"></i></div>'
                : '';
            return `
                <div class="trace-step${isRecovered ? ' trace-step-recovered' : ''}" style="--step-color:${color}">
                    <div class="trace-dot"></div>
                    <span class="trace-label">${cleanStep}</span>
                    ${recoveryIcon}
                    ${arrow}
                </div>`;
        }).join('');
        return `<div class="agent-trace">${steps}</div>`;
    };

    // ── Build appointment card HTML ────────────────────────────────
    const buildAppointmentCard = (apt) => {
        if (!apt) return '';
        const urgentClass = apt.is_emergency ? ' apt-card-urgent' : '';
        const urgentBadge = apt.is_emergency
            ? '<span class="apt-urgent-badge"><i class="fa-solid fa-triangle-exclamation"></i> URGENT</span>'
            : '';
        return `
            <div class="apt-card${urgentClass}">
                <div class="apt-card-header">
                    <i class="fa-solid fa-calendar-check"></i>
                    <strong>Appointment Confirmed</strong>
                    ${urgentBadge}
                </div>
                <div class="apt-card-body">
                    <div class="apt-row"><i class="fa-solid fa-user-doctor"></i><span>${apt.doctor_name}</span></div>
                    <div class="apt-row"><i class="fa-solid fa-stethoscope"></i><span>${apt.doctor_specialty}</span></div>
                    <div class="apt-row"><i class="fa-solid fa-clock"></i><span>${apt.date_time}</span></div>
                    <div class="apt-row"><i class="fa-solid fa-comment-medical"></i><span>${apt.reason}</span></div>
                    ${apt.doctor_contact ? `<div class="apt-row"><i class="fa-solid fa-phone"></i><span>${apt.doctor_contact}</span></div>` : ''}
                </div>
            </div>`;
    };

    // ── Build lab test card HTML ───────────────────────────────────
    const buildLabCard = (lab) => {
        if (!lab) return '';
        const urgentClass = lab.urgent ? ' lab-card-urgent' : '';
        return `
            <div class="lab-card${urgentClass}">
                <div class="lab-card-header">
                    <i class="fa-solid fa-flask"></i>
                    <strong>Lab Test Scheduled</strong>
                    ${lab.urgent ? '<span class="apt-urgent-badge"><i class="fa-solid fa-bolt"></i> URGENT</span>' : ''}
                </div>
                <div class="apt-card-body">
                    <div class="apt-row"><i class="fa-solid fa-vial"></i><span>${lab.test_name}</span></div>
                    <div class="apt-row"><i class="fa-solid fa-calendar"></i><span>${lab.scheduled_date}</span></div>
                    <div class="apt-row"><i class="fa-solid fa-circle-info"></i><span>Status: ${lab.status}</span></div>
                </div>
            </div>`;
    };

    // ── Severity helpers ────────────────────────────────────────────
    const SEVERITY_COLORS = { Mild:'#10b981', Moderate:'#f59e0b', Severe:'#ef4444', Critical:'#dc2626' };

    const getSeverityLabel = (score) => {
        if (score <= 0)  return 'Unknown';
        if (score <= 3)  return 'Mild';
        if (score <= 6)  return 'Moderate';
        if (score <= 9)  return 'Severe';
        return 'Critical';
    };

    // ── Build symptoms / severity badge HTML ─────────────────────
    const buildSymptomBadges = (symptoms, severity, severityLevel) => {
        if (!symptoms || symptoms.length === 0) return '';
        const label = severityLevel || getSeverityLabel(severity);
        const color = SEVERITY_COLORS[label] || '#64748b';
        const badges = symptoms.map(s => `<span class="symptom-badge">${escapeHtml(s)}</span>`).join('');
        return `
            <div class="symptoms-row">
                ${badges}
                <span class="severity-badge" style="background:${color}">
                    ${label} &nbsp;·&nbsp; ${severity}/10
                </span>
            </div>`;
    };

    // ── Planner task status icons ────────────────────────────────────
    const TASK_STATUS = {
        completed: { icon: 'fa-circle-check',  label: 'Done',     color: '#10b981' },
        recovered: { icon: 'fa-rotate-right',  label: 'Recovered', color: '#f59e0b' },
        failed:    { icon: 'fa-circle-xmark',  label: 'Partial',  color: '#ef4444' },
        skipped:   { icon: 'fa-circle-minus',  label: 'Skipped',  color: '#64748b' },
        running:   { icon: 'fa-spinner',       label: 'Running',  color: '#3b82f6' },
        pending:   { icon: 'fa-circle',        label: 'Pending',  color: '#475569' },
    };

    const buildPlannerTasksHTML = (tasks) => {
        if (!tasks || tasks.length === 0) return '';
        const rows = tasks
            .filter(t => t.status !== 'pending' && t.status !== 'running')
            .map(t => {
                const meta = TASK_STATUS[t.status] || TASK_STATUS.pending;
                const parallelTag = t.parallel
                    ? '<span class="task-parallel">parallel</span>' : '';
                return `
                    <li class="planner-task" style="--task-color:${meta.color}">
                        <i class="fa-solid ${meta.icon}"></i>
                        <div class="task-info">
                            <span class="task-step">${escapeHtml(t.step)}</span>
                            <span class="task-desc">${escapeHtml(t.description)}</span>
                        </div>
                        <span class="task-status">${meta.label}</span>
                        ${parallelTag}
                    </li>`;
            }).join('');
        return `
            <div class="planner-section">
                <span class="pipe-label"><i class="fa-solid fa-list-check"></i> Planner Tasks</span>
                <ul class="planner-list">${rows}</ul>
            </div>`;
    };

    // ── Build pipeline summary panel HTML ────────────────────────
    const buildPipelineSummary = (data) => {
        const summary      = data.pipeline_summary;
        const recoveryUser = data.recovery_log_user || [];
        const recoveryDebug= data.recovery_log || [];
        const finalJson    = data.final_json;
        const tasks        = data.planner_tasks || (summary && summary.planner_tasks) || [];

        if (!summary && !finalJson) return '';

        const sev         = (summary && summary.severity) || { level: data.severity_level, score: data.severity };
        const pipe        = (summary && summary.pipeline) || {};
        const failedCount = pipe.agents_failed || 0;
        const statusColor = failedCount > 0 ? '#f59e0b' : '#10b981';

        const recoveryUserHTML = recoveryUser.length > 0
            ? `<ul class="recovery-user-list">${recoveryUser.map(r =>
                `<li><i class="fa-solid fa-shield-heart"></i> ${escapeHtml(r)}</li>`
              ).join('')}</ul>`
            : '';

        const recoveryDebugHTML = recoveryDebug.length > 0
            ? `<ul class="recovery-debug-list">${recoveryDebug.map(r =>
                `<li>${escapeHtml(r)}</li>`
              ).join('')}</ul>`
            : '<p class="section-description">No debug recoveries recorded.</p>';

        const jsonBlock = finalJson
            ? `<pre class="json-block">${escapeHtml(JSON.stringify(finalJson, null, 2))}</pre>`
            : '';

        return `
            <details class="pipeline-summary">
                <summary>
                    <i class="fa-solid fa-diagram-project"></i>
                    Care Plan Details
                    <span class="pipe-status" style="background:${statusColor}20;color:${statusColor}">
                        ${(pipe.agents_run || tasks.filter(t => t.status === 'completed').length)} steps completed
                    </span>
                </summary>
                <div class="pipe-body">
                    ${buildPlannerTasksHTML(tasks)}
                    <div class="pipe-grid">
                        <div class="pipe-item">
                            <span class="pipe-label">Severity</span>
                            <span class="pipe-val">${sev.level || 'Unknown'} (${sev.score || 0}/10)</span>
                        </div>
                        <div class="pipe-item">
                            <span class="pipe-label">Category</span>
                            <span class="pipe-val">${(summary && summary.symptom_category) || '—'}</span>
                        </div>
                        <div class="pipe-item">
                            <span class="pipe-label">Emergency</span>
                            <span class="pipe-val ${summary && summary.emergency && summary.emergency.detected ? 'pipe-emergency' : ''}">${summary && summary.emergency && summary.emergency.detected ? 'YES' : 'No'}</span>
                        </div>
                        <div class="pipe-item">
                            <span class="pipe-label">Appointment</span>
                            <span class="pipe-val">${summary && summary.appointment_booked ? 'Booked' : 'Not needed'}</span>
                        </div>
                    </div>
                    ${recoveryUser.length > 0 ? `
                        <div class="pipe-recovery pipe-recovery-user">
                            <span class="pipe-label"><i class="fa-solid fa-shield-heart"></i> What happened behind the scenes</span>
                            ${recoveryUserHTML}
                        </div>` : ''}
                    <details class="debug-section">
                        <summary><i class="fa-solid fa-code"></i> Technical details (debug)</summary>
                        <div class="debug-body">
                            <span class="pipe-label">Structured JSON response</span>
                            ${jsonBlock}
                            <span class="pipe-label debug-label">Recovery log (technical)</span>
                            ${recoveryDebugHTML}
                        </div>
                    </details>
                </div>
            </details>`;
    };

    // ── Append a chat message ──────────────────────────────────────
    const appendMessage = (text, isUser = false, data = {}) => {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${isUser ? 'user' : 'assistant agent-agentic'}`;

        if (isUser) {
            messageDiv.innerHTML = `
                <div class="message-content">
                    <p>${escapeHtml(text)}</p>
                </div>
                <div class="message-avatar">
                    <i class="fa-solid fa-user"></i>
                </div>`;
        } else {
            const traceHTML    = buildTraceHTML(data.agent_trace, data.recovery_log);
            const symHTML      = buildSymptomBadges(data.symptoms, data.severity, data.severity_level);
            const aptCardHTML  = buildAppointmentCard(data.appointment);
            const labCardHTML  = buildLabCard(data.scheduled_lab_test);
            const pipeHTML     = buildPipelineSummary(data);

            messageDiv.innerHTML = `
                <div class="message-avatar">
                    <i class="fa-solid fa-diagram-project"></i>
                </div>
                <div class="message-content">
                    <div class="message-header">
                        <span class="agent-badge agent-badge-agentic">
                            <i class="fa-solid fa-network-wired"></i> Agentic Pipeline
                        </span>
                    </div>
                    ${traceHTML}
                    ${symHTML}
                    <p>${formatText(text)}</p>
                    ${aptCardHTML}
                    ${labCardHTML}
                    ${pipeHTML}
                </div>`;
        }

        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    };

    // ── Typing indicator ──────────────────────────────────────────
    const showTypingIndicator = () => {
        const id = 'typing-' + Date.now();
        const el = document.createElement('div');
        el.className = 'message assistant typing-message';
        el.id = id;
        el.innerHTML = `
            <div class="message-avatar"><i class="fa-solid fa-robot"></i></div>
            <div class="message-content">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
                <span class="typing-label">Processing agents…</span>
            </div>`;
        chatMessages.appendChild(el);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return id;
    };

    const removeTypingIndicator = (id) => {
        const el = document.getElementById(id);
        if (el) el.remove();
    };

    // ── HTML escape helper ────────────────────────────────────────
    const escapeHtml = (str) =>
        str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

    // ── Send a message ────────────────────────────────────────────
    const sendMessage = async () => {
        const text = userInput.value.trim();
        if (!text) return;

        appendMessage(text, true);
        userInput.value = '';
        userInput.disabled = true;
        sendBtn.disabled = true;

        const typingId = showTypingIndicator();

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text, patient_id: 'P001', patient_name: 'John Doe' }),
            });
            const data = await res.json();
            removeTypingIndicator(typingId);

            // Show emergency banner if needed
            if (data.is_emergency) {
                emergencyBanner.classList.remove('hidden');
                emergencyText.textContent =
                    'Critical symptoms detected. Please call 911 or go to the nearest Emergency Room immediately.';
                // Auto-dismiss after 15s
                setTimeout(() => emergencyBanner.classList.add('hidden'), 15000);
            }

            // Show notification dot
            if (data.notification_message) {
                notifDot.style.display = 'inline-block';
            }

            appendMessage(data.response, false, data);
        } catch (err) {
            console.error('Chat error:', err);
            removeTypingIndicator(typingId);
            appendMessage('Sorry, I am having trouble connecting to the server. Please try again.', false, {});
        } finally {
            userInput.disabled = false;
            sendBtn.disabled = false;
            userInput.focus();
        }
    };

    // ── Tab switching ─────────────────────────────────────────────
    tabs.forEach(tab => {
        tab.addEventListener('click', (e) => {
            e.preventDefault();
            const target = tab.getAttribute('data-tab');

            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            tabViews.forEach(v => v.classList.remove('active'));
            document.getElementById(`${target}View`).classList.add('active');

            newChatBtn.style.display = target === 'consult' ? 'flex' : 'none';

            const titles = {
                consult:       ['Healthcare Assistant',    'Powered by Agentic AI Framework — 10 Specialized Agents'],
                records:       ['Medical Records',         'Access & review patient clinical history'],
                appointments:  ['Appointments Dashboard',  'Schedule or view patient visits'],
                doctors:       ['Our Doctors',             'Specialists available for your care'],
                knowledge:     ['Clinical Guidelines',     'AI-matched treatment protocols and medical guidelines'],
                notifications: ['Notifications',           'Appointment confirmations, lab alerts, and reminders'],
            };
            const [title, subtitle] = titles[target] || ['', ''];
            viewTitle.innerText   = title;
            viewSubtitle.innerText= subtitle;

            if (target === 'records')        fetchRecords();
            if (target === 'appointments')   fetchAppointments();
            if (target === 'doctors')        fetchDoctors();
            if (target === 'knowledge')      fetchKnowledge();
            if (target === 'notifications')  { fetchNotifications(); notifDot.style.display = 'none'; }
        });
    });

    // ── Fetch helpers ─────────────────────────────────────────────

    const fetchRecords = async () => {
        try {
            const data = await (await fetch('/api/records')).json();
            document.getElementById('recordsTableBody').innerHTML =
                data.map(pt => `
                    <tr>
                        <td><strong>${pt.name}</strong></td>
                        <td>${pt.age || 'N/A'}</td>
                        <td>${pt.medical_history || 'None'}</td>
                        <td><span class="allergy-tag">${pt.allergies || 'None'}</span></td>
                    </tr>`
                ).join('');
        } catch (e) { console.error(e); }
    };

    const fetchAppointments = async () => {
        try {
            const data = await (await fetch('/api/appointments')).json();
            const el = document.getElementById('appointmentsList');
            if (!data.length) {
                el.innerHTML = '<p class="section-description">No scheduled appointments.</p>';
                return;
            }
            el.innerHTML = data.map(apt => {
                const doctorStr = apt.doctor_name
                    ? `<p><i class="fa-solid fa-user-doctor"></i> ${apt.doctor_name} (${apt.doctor_specialty || ''})</p>`
                    : '';
                return `
                    <div class="appointment-item">
                        <div class="apt-details">
                            <h4>${apt.patient_name}</h4>
                            <p><i class="fa-solid fa-clock"></i> ${new Date(apt.date_time).toLocaleString()}</p>
                            <p><i class="fa-solid fa-comment-medical"></i> ${apt.reason}</p>
                            ${doctorStr}
                        </div>
                        <span class="apt-status">${apt.status}</span>
                    </div>`;
            }).join('');
        } catch (e) { console.error(e); }
    };

    const fetchDoctors = async () => {
        try {
            const data = await (await fetch('/api/doctors')).json();
            const grid = document.getElementById('doctorsGrid');
            grid.innerHTML = data.map(doc => `
                <div class="doctor-card">
                    <div class="doctor-avatar">
                        <i class="fa-solid fa-user-doctor"></i>
                    </div>
                    <div class="doctor-info">
                        <h4>${doc.name}</h4>
                        <span class="doctor-specialty">${doc.specialty}</span>
                        <p class="doctor-contact"><i class="fa-solid fa-phone"></i> ${doc.contact}</p>
                    </div>
                </div>`
            ).join('');
        } catch (e) { console.error(e); }
    };

    const fetchKnowledge = async () => {
        try {
            const data = await (await fetch('/api/knowledge')).json();
            document.getElementById('knowledgeGrid').innerHTML =
                data.map(item => `
                    <div class="knowledge-card">
                        <h4>${item.topic}</h4>
                        <p>${item.guideline}</p>
                    </div>`
                ).join('');
        } catch (e) { console.error(e); }
    };

    const fetchNotifications = async () => {
        try {
            const data = await (await fetch('/api/notifications')).json();
            const el = document.getElementById('notificationsList');
            if (!data.length) {
                el.innerHTML = '<p class="section-description">No notifications yet.</p>';
                return;
            }
            el.innerHTML = data.map(n => `
                <div class="notification-item">
                    <div class="notif-icon"><i class="fa-solid fa-bell"></i></div>
                    <div class="notif-body">
                        <pre class="notif-message">${escapeHtml(n.message)}</pre>
                        <span class="notif-time">${new Date(n.sent_at).toLocaleString()} · ${n.channel}</span>
                    </div>
                </div>`
            ).join('');
        } catch (e) { console.error(e); }
    };

    // ── Appointment form ──────────────────────────────────────────
    document.getElementById('appointmentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
            const res = await fetch('/api/appointments', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    patient_name: 'John Doe',
                    date_time:    document.getElementById('aptDateTime').value,
                    reason:       document.getElementById('aptReason').value,
                }),
            });
            if (res.ok) {
                document.getElementById('aptDateTime').value = '';
                document.getElementById('aptReason').value   = '';
                fetchAppointments();
            }
        } catch (err) { console.error(err); }
    });

    // ── New chat ──────────────────────────────────────────────────
    newChatBtn.addEventListener('click', async () => {
        await fetch('/api/reset', { method: 'POST' });
        chatMessages.innerHTML = WELCOME_HTML;
        userInput.value = '';
        emergencyBanner.classList.add('hidden');
        userInput.focus();
    });

    // ── Send button & Enter key ───────────────────────────────────
    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') sendMessage(); });
});
