frappe.query_reports["SG Permits Expiring"] = {
	filters: [
		{ fieldname: "days", label: __("Within (days)"), fieldtype: "Int", default: 14 },
		{ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site" },
	],
};
