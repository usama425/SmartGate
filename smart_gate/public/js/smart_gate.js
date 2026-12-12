frappe.provide("smart_gate");

// where the desk lives: /desk from Frappe v16, /app before
smart_gate.desk = "/desk";

smart_gate.COLORS = {
	Expected: "blue",
	"Checked In": "green",
	"Checked Out": "gray",
	Cancelled: "gray",
	"No Show": "orange",
	Denied: "red",
	Draft: "gray",
	Requested: "orange",
	Approved: "green",
	Active: "green",
	Suspended: "orange",
	Closed: "gray",
	Expired: "red",
	Rejected: "red",
	Confirmed: "blue",
	Completed: "gray",
	Received: "orange",
	Collected: "green",
	Returned: "gray",
	Valid: "green",
	Open: "orange",
	Safe: "green",
	Missing: "red",
	"Not Checked": "gray",
	In: "green",
	Out: "gray",
};

smart_gate.e = (value) => frappe.utils.escape_html(value == null ? "" : String(value));

smart_gate.call = (method, args) => frappe.xcall(`smart_gate.api.${method}`, args || {});

smart_gate.num = (value, decimals = 3) => (value == null || value === "" ? "—" : format_number(value, null, decimals));

smart_gate.pct = (value, decimals = 1) => (value == null ? "—" : `${flt(value, decimals)}%`);

smart_gate.money = (value, currency) => format_currency(value || 0, currency || frappe.defaults.get_default("currency"));

smart_gate.pill = (text, color) =>
	`<span class="indicator-pill ${color || smart_gate.COLORS[text] || "gray"}">${smart_gate.e(__(text))}</span>`;

smart_gate.indicator = (status, field = "status") => [__(status), smart_gate.COLORS[status] || "gray", `${field},=,${status}`];

smart_gate.url = (doctype, name) => `${smart_gate.desk}/${frappe.router.slug(doctype)}${name ? "/" + encodeURIComponent(name) : ""}`;

smart_gate.link = (doctype, name, label) => `<a href="${smart_gate.url(doctype, name)}">${smart_gate.e(label || name)}</a>`;

smart_gate.kpi = (label, value, color, href) => `
	<a class="sg-kpi ${color || ""}" ${href ? `href="${href}"` : ""}>
		<div class="sg-kpi-value">${value}</div>
		<div class="sg-kpi-label">${smart_gate.e(label)}</div>
	</a>`;

smart_gate.table = (columns, rows, empty) => {
	if (!rows.length) return `<div class="sg-empty">${smart_gate.e(empty || __("Nothing here yet."))}</div>`;
	const head = columns.map((c) => `<th class="${c.num ? "num" : ""}">${smart_gate.e(c.label)}</th>`).join("");
	const body = rows
		.map((r) => `<tr>${columns.map((c) => `<td class="${c.num ? "num" : ""}">${c.html ? c.html(r) : smart_gate.e(r[c.field])}</td>`).join("")}</tr>`)
		.join("");
	return `<table class="sg-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
};
