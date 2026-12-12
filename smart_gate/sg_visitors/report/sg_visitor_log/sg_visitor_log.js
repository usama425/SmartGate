frappe.query_reports["SG Visitor Log"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site" },
		{ fieldname: "host", label: __("Host"), fieldtype: "Link", options: "User" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nExpected\nChecked In\nChecked Out\nCancelled\nNo Show\nDenied" },
	],
};
