"use strict";
titleMap.company = "מרכז החברה";

function companyEvent(text, chatId) {
  return v1("manager/intake", "POST", {
    text, source_id: "local-dashboard", event_id: crypto.randomUUID(),
    device_id: "owner-dashboard", chat_id: chatId,
    occurred_at: Date.now() / 1000, source_kind: "chat"
  });
}

async function loadCompany() {
  const [status, departments, loops, intake, work, sync] = await Promise.all([
    v1("manager/status"), v1("manager/departments"), v1("manager/automations"),
    v1("manager/intake"), v1("manager/work"), v1("manager/sync")
  ]);
  $("company-metrics").replaceChildren();
  for (const [value, label] of [[status.departments, "מחלקות"],
    [loops.length, "מחזורי עבודה"], [intake.length, "פריטים שנקלטו"],
    [status.global_done_allowed ? "אומת" : "יש עבודה פתוחה", "מצב כולל"]]) {
    const item = node("div", "metric");
    item.append(node("strong", "", value), node("span", "", label));
    $("company-metrics").append(item);
  }
  listing("company-departments", departments, d =>
    card(d.name_he || d.name || d.title || d.id,
      d.manager_name || d.manager || "תפקיד מוגדר", d.responsibility_he || d.description || "").item);
  const selected = $("company-department-select").value;
  $("company-department-select").replaceChildren();
  for (const d of departments) {
    const option = node("option", "", d.name_he || d.name || d.title || d.id);
    option.value = d.id; option.selected = selected === d.id;
    $("company-department-select").append(option);
  }
  listing("company-loops", loops, s => card(s.title, labelState(s.status),
    "הריצה הבאה: " + date(s.next_run_at)).item);
  listing("company-intake", intake, p => card(p.title || p.text || "פריט שנקלט",
    labelState(p.mission_status || p.status || p.state), p.next_action || p.reason || "נשמר עם מקור ההוראה.").item);
  listing("company-work", work, a => card(a.mission?.title || a.title || "עבודה שנמסרה",
    labelState(a.mission?.status || a.status), "מזהה משימה: " + a.mission_id).item);
  $("company-sync").textContent = "הקליטה המקומית פעילה. הסנכרון זמין למקורות שנרשמו וחוברו במפורש.";
}

const companyPreviousLoadTab = loadTab;
loadTab = async function () {
  await companyPreviousLoadTab();
  if (currentTab === "company") { await loadSources(); await loadCompany(); }
};
$("company-install-loops").addEventListener("click", () => busy($("company-install-loops"), async () => {
  await v1("manager/automations", "POST", {});
  await loadCompany(); notice("חמשת מחזורי העבודה נשמרו. אני ממשיך איתך לפי התור.");
}));
bindForm("company-intake-form", async form => {
  await companyEvent(dataForm(form).text, "task-intake");
  form.reset(); await loadCompany(); notice("שמרתי את הדברים לבדיקה ולהמשך. <3");
});
bindForm("company-work-form", async form => {
  const body = dataForm(form);
  body.source_ids = Array.from(form.elements.source_ids.selectedOptions).map(x => x.value);
  body.idempotency_key = crypto.randomUUID();
  await v1("manager/work", "POST", body);
  await loadCompany(); notice("המשימה נוספה לתור, עם מקור ודרך לבדוק את התוצאה.");
});
const companyPreviousStreamChat = streamChat;
streamChat = async function (question) {
  await companyEvent(question, "main-chat");
  return companyPreviousStreamChat(question);
};
