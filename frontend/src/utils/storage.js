export const STORAGE_PREFIX = "medsafe_sessions_v1";
export const SETTINGS_PREFIX = "medsafe_settings_v1";
export const CABINET_PREFIX = "medsafe_cabinet_v1";
export const USER_STORAGE_KEY = "medsafe_google_user_v1";

export const DEFAULT_SETTINGS = {
  theme: "dark", // "dark" | "light" | "system"
  fontSize: "md", // "sm" | "md" | "lg"
  sendKey: "enter", // "enter" | "ctrl_enter"
  autoOpenEvidence: false,
  includeAi: true,
  showMlPredictions: true,
  showExpiredBadge: true,
  maxSessions: 50, // 20 | 50 | 100
};

export function getSessionKey(user) {
  return user?.sub ? `${STORAGE_PREFIX}_${user.sub}` : `${STORAGE_PREFIX}_guest`;
}

export function getSettingsKey(user) {
  return user?.sub ? `${SETTINGS_PREFIX}_${user.sub}` : `${SETTINGS_PREFIX}_guest`;
}

export function getCabinetKey(user) {
  return user?.sub ? `${CABINET_PREFIX}_${user.sub}` : `${CABINET_PREFIX}_guest`;
}

export function makeSession(title = "Phiên kiểm tra mới") {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title,
    messages: [],
    createdAt: Date.now(),
    pinned: false,
  };
}

export function isValidSession(s) {
  return (
    s &&
    typeof s === "object" &&
    typeof s.id === "string" &&
    typeof s.title === "string" &&
    Array.isArray(s.messages)
  );
}

export function isValidCabinetItem(item) {
  return (
    item &&
    typeof item === "object" &&
    typeof item.id === "number" &&
    typeof item.ten_thuoc_short === "string"
  );
}

export function loadSessions(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        const valid = parsed.filter(isValidSession).map((s) => ({
          ...s,
          pinned: Boolean(s.pinned),
        }));
        if (valid.length > 0) return valid;
      }
    }
  } catch {
    // ignore storage errors
  }
  return [makeSession()];
}

export function loadSettings(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {
        return {
          ...DEFAULT_SETTINGS,
          theme: ["dark", "light", "system"].includes(parsed.theme)
            ? parsed.theme
            : DEFAULT_SETTINGS.theme,
          fontSize: ["sm", "md", "lg"].includes(parsed.fontSize)
            ? parsed.fontSize
            : DEFAULT_SETTINGS.fontSize,
          sendKey: ["enter", "ctrl_enter"].includes(parsed.sendKey)
            ? parsed.sendKey
            : DEFAULT_SETTINGS.sendKey,
          autoOpenEvidence:
            typeof parsed.autoOpenEvidence === "boolean"
              ? parsed.autoOpenEvidence
              : DEFAULT_SETTINGS.autoOpenEvidence,
          includeAi:
            typeof parsed.includeAi === "boolean"
              ? parsed.includeAi
              : DEFAULT_SETTINGS.includeAi,
          showMlPredictions:
            typeof parsed.showMlPredictions === "boolean"
              ? parsed.showMlPredictions
              : DEFAULT_SETTINGS.showMlPredictions,
          showExpiredBadge:
            typeof parsed.showExpiredBadge === "boolean"
              ? parsed.showExpiredBadge
              : DEFAULT_SETTINGS.showExpiredBadge,
          maxSessions: [20, 50, 100].includes(parsed.maxSessions)
            ? parsed.maxSessions
            : DEFAULT_SETTINGS.maxSessions,
        };
      }
    }
  } catch {
    // ignore storage errors
  }
  return { ...DEFAULT_SETTINGS };
}

export function loadCabinet(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        return parsed.filter(isValidCabinetItem).map((item) => ({
          ...item,
          active: item.active !== false,
          note: typeof item.note === "string" ? item.note : "",
          addedAt: typeof item.addedAt === "number" ? item.addedAt : Date.now(),
        }));
      }
    }
  } catch {
    // ignore storage errors
  }
  return [];
}

export function getStorageSizeKb(...keys) {
  try {
    let bytes = 0;
    keys.forEach((key) => {
      const raw = localStorage.getItem(key) || "";
      bytes += new Blob([raw]).size;
    });
    return (bytes / 1024).toFixed(1);
  } catch {
    return "0.0";
  }
}
