frappe.query_reports["SG Overstays"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site" },
		{ fieldname: "min_minutes", label: __("At Least (minutes over)"), fieldtype: "Int", default: 15 },
	],
};
