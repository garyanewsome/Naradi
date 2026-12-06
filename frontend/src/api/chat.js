// Chat: attachments, models, and saved conversations.
import { apiFetch } from './http';

export async function uploadAttachment(file) {
  // No Content-Type header set here on purpose — the browser fills in
  // the multipart boundary itself when the body is a FormData, and
  // apiFetch already just spreads whatever opts it's given.
  const formData = new FormData();
  formData.append('file', file);
  const res = await apiFetch('/uploads', { method: 'POST', body: formData });
  if (!res.ok) throw new Error('Upload failed: ' + res.status);
  return res.json();
}

export async function getModels() {
  const res = await apiFetch('/models');
  const data = await res.json();
  return data.models;
}

export async function listConversations() {
  const res = await apiFetch('/conversations');
  const data = await res.json();
  return data.conversations;
}

export async function getConversation(id) {
  const res = await apiFetch('/conversations/' + id);
  if (!res.ok) return null;
  return res.json();
}

export async function renameConversation(id, title) {
  await apiFetch('/conversations/' + id, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  });
}

export async function deleteConversation(id) {
  await apiFetch('/conversations/' + id, { method: 'DELETE' });
}

export async function deleteMessage(conversationId, messageId) {
  await apiFetch(`/conversations/${conversationId}/messages/${messageId}`, { method: 'DELETE' });
}

// resendMessage isn't here — like /chat, it's a streaming response, so
// ChatView.jsx calls it directly via fetch+reader rather than through this
// file's JSON-returning apiFetch wrapper.
