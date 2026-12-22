export const STATUS_LABELS = {
  exact: "Khớp chính xác",
  ambiguous: "Nhiều biến thể",
  suggestion: "Gợi ý gần nhất",
  not_found: "Không tìm thấy",
};

export function getVerdict(analysis) {
  const hasMajor = analysis.interactions.some((i) => i.level === "Major");
  const hasDup = analysis.duplicate_ingredients.length > 0;
  if (hasMajor || hasDup) {
    return {
      solid: true,
      severity: "high",
      label: "Cần thận trọng cao — phát hiện trùng hoạt chất hoặc tương tác nghiêm trọng",
    };
  }
  const hasOther =
    analysis.interactions.length > 0 ||
    analysis.herbal_warnings.length > 0 ||
    analysis.unmapped_warnings.length > 0;
  if (hasOther) {
    return {
      solid: false,
      severity: "medium",
      label: "Cần lưu ý — có tương tác hoặc thuốc chưa đủ dữ liệu",
    };
  }
  return {
    solid: false,
    severity: "low",
    label: "Chưa ghi nhận tương tác trong DDInter 2.0",
  };
}

export function sessionHasHighRisk(session) {
  if (!session?.messages) return false;
  return session.messages.some((m) => {
    if (m.role !== "analysis" || !m.data) return false;
    return (
      m.data.duplicate_ingredients?.length > 0 ||
      m.data.interactions?.some((it) => it.level === "Major")
    );
  });
}

export function getInteractionCounts(analysis) {
  const counts = { major: 0, moderate: 0, minor: 0, unknown: 0 };
  (analysis?.interactions || []).forEach((it) => {
    if (it.level === "Major") counts.major += 1;
    else if (it.level === "Moderate") counts.moderate += 1;
    else if (it.level === "Minor") counts.minor += 1;
    else counts.unknown += 1;
  });
  return counts;
}

export function getActiveSelectedIds(msg) {
  const skipped = msg.skippedIndices || {};
  const ids = [];
  (msg.results || []).forEach((_, idx) => {
    if (!skipped[idx] && msg.selectedIds?.[idx]) {
      ids.push(msg.selectedIds[idx]);
    }
  });
  return ids;
}

export function formatDateTime(ts) {
  if (!ts) return "";
  try {
    return new Intl.DateTimeFormat("vi-VN", {
      dateStyle: "short",
      timeStyle: "short",
    }).format(new Date(ts));
  } catch {
    return "";
  }
}

export function formatAnalysisForCopy(a) {
  const verdict = getVerdict(a);
  const lines = [
    `# Kết quả kiểm tra MedSafe AI`,
    `Kết luận: ${verdict.label}`,
    "",
    `## Thuốc đã chọn (${a.selected_drugs.length})`,
    ...a.selected_drugs.map(
      (d) =>
        `- ${d.ten_thuoc_short}${d.hoat_chat_raw ? ` (${d.hoat_chat_raw})` : ""}${
          d.ham_luong ? ` — ${d.ham_luong}` : ""
        }`
    ),
  ];

  if (a.duplicate_ingredients.length > 0) {
    lines.push("", "## Trùng hoạt chất");
    a.duplicate_ingredients.forEach((d) => {
      lines.push(`- ${d.ingredient}: ${d.drugs.join(", ")}`);
    });
  }

  if (a.interactions.length > 0) {
    lines.push("", "## Tương tác thuốc");
    a.interactions.forEach((it) => {
      const ml =
        it.level === "Unknown" && it.ml_pred_level
          ? ` [ML tham khảo: ${it.ml_pred_level} ${Math.round((it.ml_confidence || 0) * 100)}%]`
          : "";
      lines.push(
        `- [${it.level}] ${it.drug_a_vn} + ${it.drug_b_vn} (${it.ingredient_a} × ${it.ingredient_b}): ${it.level_vi}${ml}`
      );
    });
  }

  const warnings = [...a.herbal_warnings, ...a.unmapped_warnings];
  if (warnings.length > 0) {
    lines.push("", "## Lưu ý thiếu dữ liệu / Đông dược");
    warnings.forEach((w) => lines.push(`- ${w}`));
  }

  if (a.explanation) {
    lines.push("", "## Diễn giải tiếng Việt", a.explanation);
  }

  lines.push(
    "",
    "---",
    "Lưu ý: Thông tin chỉ mang tính tham khảo, không thay thế tư vấn của bác sĩ hoặc dược sĩ."
  );
  return lines.join("\n");
}
