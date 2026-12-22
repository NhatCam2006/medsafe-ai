const API_BASE = (import.meta.env.VITE_API_BASE || "/api").replace(/\/+$/, "");

export async function getHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error("Không kết nối được backend");
  return res.json();
}

export async function resolveDrugs(queries, signal) {
  const res = await fetch(`${API_BASE}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ queries }),
    signal,
  });
  if (!res.ok) throw new Error("Lỗi khi chuẩn hóa tên thuốc");
  return res.json();
}

export async function resolveFromText(text, signal) {
  const res = await fetch(`${API_BASE}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
    signal,
  });
  if (!res.ok) throw new Error("Lỗi khi trích xuất tên thuốc");
  return res.json();
}

export async function analyzeDrugs(drugIds, includeAi = true, signal) {
  const res = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ drug_ids: drugIds, include_ai: includeAi }),
    signal,
  });
  if (!res.ok) throw new Error("Lỗi khi phân tích tương tác thuốc");
  return res.json();
}
